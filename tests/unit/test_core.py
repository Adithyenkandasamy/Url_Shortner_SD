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
