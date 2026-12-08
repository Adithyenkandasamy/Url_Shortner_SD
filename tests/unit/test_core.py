"""Unit tests for core components: logging, lifespan, and rate limiter."""

import json
import logging
from unittest.mock import AsyncMock, MagicMock, patch
import pytest
from fastapi import FastAPI, Request
from app.core.lifespan import lifespan
from app.core.logging import StructuredJSONFormatter, correlation_id_ctx, setup_logging
from app.api.dependencies import check_rate_limit
from app.domain.exceptions import RateLimitExceededError


class TestCore:
    """Test suite for core logging, lifecycle, and security dependencies."""

    def test_structured_json_formatter(self):
        formatter = StructuredJSONFormatter()
        record = logging.LogRecord(
            name="test_logger",
            level=logging.INFO,
            pathname=__file__,
            lineno=10,
            msg="User %s logged in",
            args=("alice",),
            exc_info=None,
        )
        correlation_id_ctx.set("test-corr-123")
        formatted = formatter.format(record)
        data = json.loads(formatted)

        assert data["level"] == "INFO"
        assert data["logger"] == "test_logger"
        assert data["message"] == "User alice logged in"
        assert data["correlation_id"] == "test-corr-123"
        assert "timestamp" in data

    def test_setup_logging(self):
        setup_logging(debug=True)
        root = logging.getLogger()
        assert root.level == logging.DEBUG
        assert len(root.handlers) > 0

    async def test_lifespan(self):
        test_app = FastAPI()
        with patch("app.core.lifespan.AnalyticsWorker") as mock_worker_cls, \
             patch("app.core.lifespan.close_redis_client", new_callable=AsyncMock), \
             patch("app.core.lifespan.close_db_engine", new_callable=AsyncMock):
            mock_worker = mock_worker_cls.return_value
            mock_worker.start = AsyncMock()
            mock_worker.stop = MagicMock()

            async with lifespan(test_app):
                assert True

    async def test_check_rate_limit_exceeded(self):
        mock_request = MagicMock(spec=Request)
        mock_request.client.host = "1.2.3.4"

        mock_redis = AsyncMock()
        mock_pipeline = AsyncMock()
        mock_pipeline.execute.return_value = [0, 1, 9999, 1]  # count=9999 > 100
        mock_redis.pipeline = MagicMock(return_value=mock_pipeline)

        with patch("app.api.dependencies.get_redis_client", return_value=mock_redis):
            with pytest.raises(RateLimitExceededError):
                await check_rate_limit(mock_request)

    async def test_check_rate_limit_allowed(self):
        mock_request = MagicMock(spec=Request)
        mock_request.client.host = "1.2.3.4"

        mock_redis = AsyncMock()
        mock_pipeline = AsyncMock()
        mock_pipeline.execute.return_value = [0, 1, 5, 1]  # count=5 <= 100
        mock_redis.pipeline = MagicMock(return_value=mock_pipeline)

        with patch("app.api.dependencies.get_redis_client", return_value=mock_redis):
            # Should not raise
            await check_rate_limit(mock_request)

    async def test_check_rate_limit_disabled_and_redis_error_fails_open(self):
        mock_request = MagicMock(spec=Request)
        mock_request.client.host = "1.2.3.4"

        with patch("app.api.dependencies.settings.RATE_LIMIT_ENABLED", False):
            await check_rate_limit(mock_request)

        mock_redis = AsyncMock()
        mock_redis.pipeline.side_effect = RuntimeError("redis unavailable")
        with patch("app.api.dependencies.get_redis_client", return_value=mock_redis):
            await check_rate_limit(mock_request)

    async def test_analytics_service_get_stats(self):
        from app.domain.exceptions import LinkNotFoundError
        from app.services.analytics_service import AnalyticsService

        mock_analytics_repo = AsyncMock()
        mock_analytics_repo.get_stats.return_value = {"short_code": "abc", "total_clicks": 3}
        mock_url_repo = AsyncMock()

        mock_url_repo.exists_by_code.return_value = False
        service = AnalyticsService(mock_analytics_repo, mock_url_repo)
        with pytest.raises(LinkNotFoundError):
            await service.get_stats("missing")

        mock_url_repo.exists_by_code.return_value = True
        stats = await service.get_stats("abc")
        assert stats["total_clicks"] == 3

    async def test_exception_handlers_rate_limit_validation_and_global(self):
        from fastapi.exceptions import RequestValidationError
        from httpx import ASGITransport, AsyncClient
        from app.api.exception_handlers import register_exception_handlers

        test_app = FastAPI()
        register_exception_handlers(test_app)

        @test_app.get("/rate-limit")
        async def trigger_rate_limit():
            raise RateLimitExceededError("Too fast")

        @test_app.get("/validation")
        async def trigger_validation():
            raise RequestValidationError([{"loc": ("body", "url"), "msg": "bad url", "type": "value_error"}])

        @test_app.get("/boom")
        async def trigger_boom():
            raise RuntimeError("unexpected")

        transport = ASGITransport(app=test_app, raise_app_exceptions=False)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            r1 = await ac.get("/rate-limit")
            assert r1.status_code == 429
            assert r1.headers["Retry-After"] == "60"

            r2 = await ac.get("/validation")
            assert r2.status_code == 422
            assert r2.json()["error"]["code"] == "VALIDATION_ERROR"

            r3 = await ac.get("/boom")
            assert r3.status_code == 500
            assert r3.json()["error"]["code"] == "INTERNAL_SERVER_ERROR"

    async def test_session_get_db_and_close_engine(self):
        from app.infrastructure.database import session as db_session_mod

        mock_session = AsyncMock()
        mock_cm = AsyncMock()
        mock_cm.__aenter__.return_value = mock_session
        mock_cm.__aexit__.return_value = False
        mock_factory = MagicMock(return_value=mock_cm)

        # Normal commit path
        with patch.object(db_session_mod, "get_session_factory", return_value=mock_factory):
            gen = db_session_mod.get_db_session()
            s = await gen.__anext__()
            assert s is mock_session
            with pytest.raises(StopAsyncIteration):
                await gen.__anext__()
            mock_session.commit.assert_awaited_once()

        # Rollback path on exception
        mock_session.reset_mock()
        with patch.object(db_session_mod, "get_session_factory", return_value=mock_factory):
            gen = db_session_mod.get_db_session()
            await gen.__anext__()
            with pytest.raises(ValueError):
                await gen.athrow(ValueError("db fail"))
            mock_session.rollback.assert_awaited_once()

        # close_db_engine disposes engine
        mock_engine = AsyncMock()
        with patch.object(db_session_mod, "_engine", mock_engine), \
             patch.object(db_session_mod, "_session_factory", MagicMock()):
            await db_session_mod.close_db_engine()
            mock_engine.dispose.assert_awaited_once()

    async def test_close_redis_client_and_di_factories(self):
        from app.api.dependencies import get_cache_repository, get_event_publisher
        from app.infrastructure.cache import redis_cache_repository as redis_mod

        mock_client = AsyncMock()
        with patch.object(redis_mod, "_redis_client", mock_client):
            await redis_mod.close_redis_client()
            mock_client.aclose.assert_awaited_once()

        with patch("app.api.dependencies.get_redis_client", return_value=mock_client):
            assert get_cache_repository() is not None
            assert get_event_publisher() is not None

    async def test_config_logging_exc_and_lifespan_worker_error(self):
        from app.core.config import Settings

        assert Settings.parse_debug(True) is True
        assert Settings.parse_debug(1) is True
        assert Settings.parse_debug(0) is False

        formatter = StructuredJSONFormatter()
        try:
            raise RuntimeError("sample")
        except RuntimeError:
            import sys
            record = logging.LogRecord("t", logging.ERROR, __file__, 1, "err", (), sys.exc_info())
            data = json.loads(formatter.format(record))
            assert "exception" in data

        test_app = FastAPI()
        with patch("app.core.lifespan.AnalyticsWorker") as mock_worker_cls, \
             patch("app.core.lifespan.asyncio.create_task", side_effect=RuntimeError("loop err")), \
             patch("app.core.lifespan.close_redis_client", new_callable=AsyncMock), \
             patch("app.core.lifespan.close_db_engine", new_callable=AsyncMock):
            mock_worker_cls.return_value = MagicMock()
            async with lifespan(test_app):
                assert True

    async def test_logging_extra_fields_and_sequence_generator_branches(self):
        from app.infrastructure.id_generation.sequence_id_generator import SequenceIDGenerator

        formatter = StructuredJSONFormatter()
        record = logging.LogRecord("t", logging.INFO, __file__, 1, "hi", (), None)
        record.custom_key = "custom_val"
        data = json.loads(formatter.format(record))
        assert data["custom_key"] == "custom_val"

        # SequenceIDGenerator: SQLite fallback branch
        mock_sqlite_session = AsyncMock()
        mock_sqlite_session.bind = MagicMock()
        mock_sqlite_session.bind.dialect.name = "sqlite"
        mock_res = MagicMock()
        mock_res.scalar_one.return_value = 42
        mock_sqlite_session.execute.return_value = mock_res
        gen_sqlite = SequenceIDGenerator(mock_sqlite_session)
        assert await gen_sqlite.generate_id() == 42

        # SequenceIDGenerator: PostgreSQL missing-sequence branch
        mock_pg_session = AsyncMock()
        mock_pg_session.bind = MagicMock()
        mock_pg_session.bind.dialect.name = "postgresql"
        nested_cm = AsyncMock()
        nested_cm.__aenter__.side_effect = RuntimeError("sequence does not exist")
        mock_pg_session.begin_nested = MagicMock(return_value=nested_cm)
        pg_res = MagicMock()
        pg_res.scalar_one.return_value = 7
        mock_pg_session.execute.return_value = pg_res
        gen_pg = SequenceIDGenerator(mock_pg_session, sequence_name="missing_seq")
        assert await gen_pg.generate_id() == 7

    async def test_lifespan_disabled_worker_and_pgbouncer_statement_cache(self):
        from app.infrastructure.database import session as db_session_mod

        test_app = FastAPI()
        with patch("app.core.lifespan.settings.ENABLE_EMBEDDED_WORKER", False), \
             patch("app.core.lifespan.AnalyticsWorker") as mock_worker_cls, \
             patch("app.core.lifespan.close_redis_client", new_callable=AsyncMock), \
             patch("app.core.lifespan.close_db_engine", new_callable=AsyncMock):
            async with lifespan(test_app):
                mock_worker_cls.assert_not_called()

        with patch.object(db_session_mod, "_engine", None), \
             patch.object(db_session_mod.settings, "DATABASE_URL", "postgresql+asyncpg://u:p@pgbouncer:6432/db"), \
             patch.object(db_session_mod.settings, "DB_STATEMENT_CACHE_SIZE", 0), \
             patch.object(db_session_mod, "create_async_engine") as mock_create:
            db_session_mod.get_engine()
            _, kwargs = mock_create.call_args
            assert kwargs["connect_args"] == {"statement_cache_size": 0}

    async def test_get_redis_client_standalone_and_cluster(self):
        from app.infrastructure.cache import redis_cache_repository as redis_mod

        with patch.object(redis_mod, "_redis_client", None), \
             patch.object(redis_mod.settings, "REDIS_CLUSTER_MODE", False), \
             patch.object(redis_mod, "from_url", return_value=MagicMock()) as mock_from_url:
            redis_mod.get_redis_client()
            mock_from_url.assert_called_once()

        with patch.object(redis_mod, "_redis_client", None), \
             patch.object(redis_mod.settings, "REDIS_CLUSTER_MODE", True), \
             patch.object(redis_mod.RedisCluster, "from_url", return_value=MagicMock()) as mock_cluster_url:
            redis_mod.get_redis_client()
            mock_cluster_url.assert_called_once()
