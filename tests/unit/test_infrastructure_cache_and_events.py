"""Unit tests for Redis cache repository and event publisher."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock
import pytest
from redis.exceptions import RedisError

from app.domain.entities.click_event import ClickEvent
from app.infrastructure.cache.redis_cache_repository import RedisCacheRepository
from app.infrastructure.events.redis_event_publisher import RedisStreamEventPublisher


class TestRedisInfrastructure:
    """Test suite for Redis Cache Repository and Event Publisher."""

    async def test_redis_cache_get_success(self):
        mock_redis = AsyncMock()
        mock_redis.get.return_value = '{"foo": "bar"}'
        repo = RedisCacheRepository(mock_redis)

        val = await repo.get("key1")
        assert val == '{"foo": "bar"}'
        mock_redis.get.assert_awaited_once_with("key1")

    async def test_redis_cache_get_error_fallback(self):
        mock_redis = AsyncMock()
        mock_redis.get.side_effect = RedisError("Connection lost")
        repo = RedisCacheRepository(mock_redis)

        val = await repo.get("key1")
        assert val is None

    async def test_redis_cache_set_with_and_without_ttl(self):
        mock_redis = AsyncMock()
        repo = RedisCacheRepository(mock_redis)

        assert await repo.set("key1", "val1", ttl=60) is True
        mock_redis.set.assert_awaited_with("key1", "val1", ex=60)

        assert await repo.set("key2", "val2", ttl=None) is True
        mock_redis.set.assert_awaited_with("key2", "val2")

    async def test_redis_cache_set_error_fallback(self):
        mock_redis = AsyncMock()
        mock_redis.set.side_effect = RedisError("OOM")
        repo = RedisCacheRepository(mock_redis)

        assert await repo.set("key1", "val1") is False

    async def test_redis_cache_delete_and_exists(self):
        mock_redis = AsyncMock()
        mock_redis.delete.return_value = 1
        mock_redis.exists.return_value = 1
        repo = RedisCacheRepository(mock_redis)

        assert await repo.delete("key1") is True
        assert await repo.exists("key1") is True

        mock_redis.delete.side_effect = RedisError("Error")
        assert await repo.delete("key1") is False

        mock_redis.exists.side_effect = RedisError("Error")
        assert await repo.exists("key1") is False

    async def test_redis_event_publisher_success(self):
        mock_redis = AsyncMock()
        publisher = RedisStreamEventPublisher(client=mock_redis, stream_name="test_stream")

        now = datetime.now(timezone.utc)
        event = ClickEvent(
            short_code="abc",
            clicked_at=now,
            user_agent="Agent",
            referer="https://ref.com",
            device_category="Desktop",
        )

        await publisher.publish_click(event)
        mock_redis.xadd.assert_awaited_once()
        _, kwargs = mock_redis.xadd.call_args
        assert kwargs["maxlen"] > 0
        assert kwargs["approximate"] is True

    async def test_redis_event_publisher_error_handled(self):
        mock_redis = AsyncMock()
        mock_redis.xadd.side_effect = RedisError("Stream failure")
        publisher = RedisStreamEventPublisher(client=mock_redis, stream_name="test_stream")

        now = datetime.now(timezone.utc)
        event = ClickEvent(short_code="abc", clicked_at=now)
        # Should not raise exception
        await publisher.publish_click(event)
