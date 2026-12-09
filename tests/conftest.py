"""Pytest fixtures for unit and integration tests."""

import os
import tempfile
from collections.abc import AsyncGenerator
from datetime import datetime, timezone
from typing import Any
from pathlib import Path
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.api.dependencies import (
    check_rate_limit,
    get_cache_repository,
    get_db_session,
    get_event_publisher,
)
from app.domain.entities.click_event import ClickEvent
from app.domain.interfaces.cache_repository import CacheRepository
from app.domain.interfaces.event_publisher import EventPublisher
from app.infrastructure.database.models import Base
from app.main import app


class InMemoryCacheRepository(CacheRepository):
    """In-memory cache repository for isolated testing."""

    def __init__(self) -> None:
        self.store: dict[str, str] = {}

    async def get(self, key: str) -> str | None:
        return self.store.get(key)

    async def set(self, key: str, value: str, ttl: int | None = None) -> bool:
        self.store[key] = value
        return True

    async def delete(self, key: str) -> bool:
        if key in self.store:
            del self.store[key]
            return True
        return False

    async def exists(self, key: str) -> bool:
        return key in self.store


class InMemoryEventPublisher(EventPublisher):
    """In-memory event publisher capturing published ClickEvents."""

    def __init__(self) -> None:
        self.events: list[ClickEvent] = []

    async def publish_click(self, event: ClickEvent) -> None:
        self.events.append(event)


@pytest.fixture
def in_memory_cache() -> InMemoryCacheRepository:
    """Fixture providing in-memory cache."""
    return InMemoryCacheRepository()


@pytest.fixture
def in_memory_publisher() -> InMemoryEventPublisher:
    """Fixture providing in-memory event publisher."""
    return InMemoryEventPublisher()


from sqlalchemy.pool import NullPool

@pytest.fixture
async def test_db_engine():
    """Async test engine: uses TEST_DATABASE_URL if set, else in-memory SQLite."""
    test_db_url = os.getenv("TEST_DATABASE_URL")
    temporary_db_path: Path | None = None
    if test_db_url:
        engine = create_async_engine(test_db_url, echo=False)
    else:
        # StaticPool shares one SQLite connection across all async sessions.
        # Concurrent nested transactions then collide on savepoints. A temporary
        # file with separate connections exercises the same session boundaries
        # without sharing connection-level transaction state.
        temporary_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        temporary_db_path = Path(temporary_db.name)
        temporary_db.close()
        engine = create_async_engine(
            f"sqlite+aiosqlite:///{temporary_db_path}",
            connect_args={"check_same_thread": False},
            poolclass=NullPool,
            echo=False,
        )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield engine

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()
    if temporary_db_path is not None:
        temporary_db_path.unlink(missing_ok=True)


@pytest.fixture
async def test_db_session(test_db_engine) -> AsyncGenerator[AsyncSession, None]:
    """Provides a transactional session on the in-memory test database."""
    session_factory = async_sessionmaker(
        bind=test_db_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autocommit=False,
        autoflush=False,
    )
    async with session_factory() as session:
        yield session


@pytest.fixture
async def client(
    test_db_engine,
    in_memory_cache: InMemoryCacheRepository,
    in_memory_publisher: InMemoryEventPublisher,
) -> AsyncGenerator[AsyncClient, None]:
    """FastAPI test HTTP client with mocked dependencies."""
    session_factory = async_sessionmaker(
        bind=test_db_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autocommit=False,
        autoflush=False,
    )

    async def override_get_db_session():
        async with session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    def override_get_cache():
        return in_memory_cache

    def override_get_publisher():
        return in_memory_publisher

    async def override_rate_limit():
        pass

    app.dependency_overrides[get_db_session] = override_get_db_session
    app.dependency_overrides[get_cache_repository] = override_get_cache
    app.dependency_overrides[get_event_publisher] = override_get_publisher
    app.dependency_overrides[check_rate_limit] = override_rate_limit

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac

    app.dependency_overrides.clear()
