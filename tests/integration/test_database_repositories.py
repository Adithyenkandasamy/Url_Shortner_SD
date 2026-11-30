"""Integration tests for database repositories and sequence generator."""

from datetime import datetime, timezone
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.entities.click_event import ClickEvent
from app.domain.entities.short_url import ShortURL
from app.domain.exceptions import AliasAlreadyExistsError, LinkNotFoundError
from app.infrastructure.database.postgres_analytics_repository import PostgresAnalyticsRepository
from app.infrastructure.database.postgres_url_repository import PostgresURLRepository
from app.infrastructure.id_generation.sequence_id_generator import SequenceIDGenerator


class TestDatabaseRepositories:
    """Test suite for repository layer."""

    async def test_url_repository_crud(self, test_db_session: AsyncSession):
        repo = PostgresURLRepository(test_db_session)
        now = datetime.now(timezone.utc)

        # 1. Save
        url = ShortURL(
            id=1,
            short_code="db_test_code",
            long_url="https://example.com/db-test",
            created_at=now,
            updated_at=now,
            expires_at=None,
            is_active=True,
        )
        saved = await repo.save(url)
        assert saved.short_code == "db_test_code"

        # 2. Duplicate short_code raises AliasAlreadyExistsError
        duplicate = ShortURL(
            id=2,
            short_code="db_test_code",
            long_url="https://example.com/db-dup",
            created_at=now,
            updated_at=now,
            expires_at=None,
            is_active=True,
        )
        with pytest.raises(AliasAlreadyExistsError):
            await repo.save(duplicate)

        # 3. Exists
        assert await repo.exists_by_code("db_test_code") is True
        assert await repo.exists_by_code("nonexistent") is False

        # 4. Get
        retrieved = await repo.get_by_code("db_test_code")
        assert retrieved is not None
        assert retrieved.long_url == "https://example.com/db-test"

        # 5. Update
        retrieved.long_url = "https://example.com/db-updated"
        retrieved.is_active = False
        updated = await repo.update(retrieved)
        assert updated.long_url == "https://example.com/db-updated"
        assert updated.is_active is False

        # 6. Delete
        assert await repo.delete("db_test_code") is True
        assert await repo.delete("db_test_code") is False
        assert await repo.get_by_code("db_test_code") is None

    async def test_url_repository_update_not_found(self, test_db_session: AsyncSession):
        repo = PostgresURLRepository(test_db_session)
        now = datetime.now(timezone.utc)
        non_existent = ShortURL(
            id=999,
            short_code="ghost",
            long_url="https://ghost.org",
            created_at=now,
            updated_at=now,
        )
        with pytest.raises(LinkNotFoundError):
            await repo.update(non_existent)

    async def test_sequence_id_generator(self, test_db_session: AsyncSession):
        id_gen = SequenceIDGenerator(test_db_session)
        id1 = await id_gen.generate_id()
        assert id1 >= 1

    async def test_sequence_id_generator_creates_missing_sequence(self, test_db_session: AsyncSession):
        from sqlalchemy import text

        bind = test_db_session.bind
        if bind and bind.dialect.name == "postgresql":
            seq_name = "test_dynamic_seq"
            await test_db_session.execute(text(f"DROP SEQUENCE IF EXISTS {seq_name}"))
            id_gen = SequenceIDGenerator(test_db_session, sequence_name=seq_name)
            val = await id_gen.generate_id()
            assert val >= 1
            await test_db_session.execute(text(f"DROP SEQUENCE IF EXISTS {seq_name}"))

    async def test_analytics_repository(self, test_db_session: AsyncSession):
        repo = PostgresAnalyticsRepository(test_db_session)
        now = datetime.now(timezone.utc)

        event = ClickEvent(
            short_code="stats_test_code",
            clicked_at=now,
            user_agent="TestAgent/1.0",
            referer="https://referrer.example.com",
            device_category="Desktop",
            browser_category="Firefox",
            os_category="Linux",
        )
        await repo.record_click(event)

        stats = await repo.get_stats("stats_test_code")
        assert stats["total_clicks"] == 1
        assert stats["short_code"] == "stats_test_code"
        assert len(stats["referrers"]) == 1
        assert stats["referrers"][0]["referrer"] == "https://referrer.example.com"
        assert len(stats["devices"]) == 1
        assert stats["devices"][0]["device"] == "Desktop"

    async def test_analytics_repository_coalesce_null_dimensions(self, test_db_session: AsyncSession):
        from sqlalchemy import desc, func, select
        from sqlalchemy.dialects.postgresql import asyncpg
        from app.infrastructure.database.models import ClickEventModel

        repo = PostgresAnalyticsRepository(test_db_session)
        now = datetime.now(timezone.utc)

        await repo.record_click(
            ClickEvent(
                short_code="null_dims_code",
                clicked_at=now,
                user_agent=None,
                referer=None,
                device_category=None,
                browser_category=None,
                os_category=None,
            )
        )

        stats = await repo.get_stats("null_dims_code")
        assert stats["total_clicks"] == 1
        assert stats["referrers"] == [{"referrer": "Direct / None", "count": 1}]
        assert stats["devices"] == [{"device": "Unknown", "count": 1}]
        assert stats["browsers"] == [{"browser": "Unknown", "count": 1}]
        assert stats["operating_systems"] == [{"os": "Unknown", "count": 1}]

        # Verify asyncpg dialect reuses the same positional parameter in SELECT and GROUP BY
        dim_expr = func.coalesce(ClickEventModel.referer, "Direct / None")
        stmt = (
            select(dim_expr.label("referrer"), func.count(ClickEventModel.id).label("count"))
            .where(ClickEventModel.short_code == "null_dims_code")
            .group_by(dim_expr)
            .order_by(desc("count"))
            .limit(10)
        )
        compiled_sql = str(stmt.compile(dialect=asyncpg.dialect()))
        assert compiled_sql.count("coalesce(analytics.referer, $1::VARCHAR)") == 2
