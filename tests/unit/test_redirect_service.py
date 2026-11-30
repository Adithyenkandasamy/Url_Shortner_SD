"""Unit tests for RedirectService."""

from datetime import datetime, timedelta, timezone
import pytest
from app.domain.entities.short_url import ShortURL
from app.domain.exceptions import (
    LinkDisabledError,
    LinkExpiredError,
    LinkNotFoundError,
)
from app.services.redirect_service import RedirectService
from app.services.url_service import serialize_cached_url
from tests.conftest import InMemoryCacheRepository, InMemoryEventPublisher
from tests.unit.test_url_service import MockURLRepository


@pytest.fixture
def redirect_setup():
    repo = MockURLRepository()
    cache = InMemoryCacheRepository()
    publisher = InMemoryEventPublisher()
    service = RedirectService(repo, cache, publisher)
    return service, repo, cache, publisher


class TestRedirectService:
    """Test suite for short-code resolution and redirect logic."""

    async def test_resolve_from_cache(self, redirect_setup):
        service, repo, cache, publisher = redirect_setup
        now = datetime.now(timezone.utc)
        url = ShortURL(
            id=1,
            short_code="cached1",
            long_url="https://example.com/cached",
            created_at=now,
            updated_at=now,
            expires_at=None,
            is_active=True,
        )
        await cache.set("url:cached1", serialize_cached_url(url))

        dest = await service.resolve("cached1", user_agent="Pytest", referer="https://test.com")
        assert dest == "https://example.com/cached"

        # Check published event
        assert len(publisher.events) == 1
        event = publisher.events[0]
        assert event.short_code == "cached1"
        assert event.user_agent == "Pytest"
        assert event.referer == "https://test.com"

    async def test_resolve_from_db_cache_miss(self, redirect_setup):
        service, repo, cache, publisher = redirect_setup
        now = datetime.now(timezone.utc)
        url = ShortURL(
            id=2,
            short_code="db1",
            long_url="https://example.com/from-db",
            created_at=now,
            updated_at=now,
            expires_at=None,
            is_active=True,
        )
        await repo.save(url)

        dest = await service.resolve("db1")
        assert dest == "https://example.com/from-db"

        # Check that cache was populated
        cached = await cache.get("url:db1")
        assert cached is not None
        assert len(publisher.events) == 1

    async def test_resolve_negative_caching(self, redirect_setup):
        service, repo, cache, publisher = redirect_setup

        with pytest.raises(LinkNotFoundError):
            await service.resolve("nonexistent")

        # Verify negative cache was set
        assert await cache.exists("url:miss:nonexistent") is True

        # Second attempt should hit negative cache directly
        with pytest.raises(LinkNotFoundError):
            await service.resolve("nonexistent")

    async def test_resolve_expired_url_raises_error(self, redirect_setup):
        service, repo, cache, publisher = redirect_setup
        now = datetime.now(timezone.utc)
        url = ShortURL(
            id=3,
            short_code="expired1",
            long_url="https://example.com/expired",
            created_at=now - timedelta(days=2),
            updated_at=now - timedelta(days=2),
            expires_at=now - timedelta(hours=1),
            is_active=True,
        )
        await repo.save(url)

        with pytest.raises(LinkExpiredError):
            await service.resolve("expired1")

    async def test_resolve_disabled_url_raises_error(self, redirect_setup):
        service, repo, cache, publisher = redirect_setup
        now = datetime.now(timezone.utc)
        url = ShortURL(
            id=4,
            short_code="disabled1",
            long_url="https://example.com/disabled",
            created_at=now,
            updated_at=now,
            expires_at=None,
            is_active=False,
        )
        await repo.save(url)

        with pytest.raises(LinkDisabledError):
            await service.resolve("disabled1")

    async def test_corrupted_cache_and_publisher_error_and_ttl(self, redirect_setup):
        service, repo, cache, publisher = redirect_setup
        now = datetime.now(timezone.utc)
        naive_future = (now + timedelta(minutes=30)).replace(tzinfo=None)
        url = ShortURL(
            id=5,
            short_code="corrupt1",
            long_url="https://example.com/corrupt",
            created_at=now,
            updated_at=now,
            expires_at=naive_future,
            is_active=True,
        )
        await repo.save(url)
        await cache.set("url:corrupt1", "{broken-json")

        # Publisher failure should not fail the redirect
        async def failing_publish(event):
            raise RuntimeError("Redis stream down")

        publisher.publish_click = failing_publish
        dest = await service.resolve("corrupt1")
        assert dest == "https://example.com/corrupt"

        # _calculate_ttl with past expiration returns 1
        past = now - timedelta(seconds=5)
        assert service._calculate_ttl(past) == 1
