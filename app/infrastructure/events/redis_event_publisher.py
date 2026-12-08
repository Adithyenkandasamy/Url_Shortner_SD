"""Event publisher using Redis Streams."""

import json
from dataclasses import asdict
from redis.asyncio import Redis
from redis.exceptions import RedisError
from app.core.config import settings
from app.core.logging import logger
from app.domain.entities.click_event import ClickEvent
from app.domain.interfaces.event_publisher import EventPublisher
from app.infrastructure.cache.redis_cache_repository import get_redis_client


class RedisStreamEventPublisher(EventPublisher):
    """Publishes ClickEvents to a Redis Stream for asynchronous ingestion."""

    def __init__(self, client: Redis | None = None, stream_name: str | None = None) -> None:
        self._client = client or get_redis_client()
        self._stream_name = stream_name or settings.ANALYTICS_STREAM_NAME

    async def publish_click(self, event: ClickEvent) -> None:
        """Publish click event to Redis Stream."""
        try:
            payload = {
                "event_id": event.event_id,
                "short_code": event.short_code,
                "clicked_at": event.clicked_at.isoformat(),
                "user_agent": event.user_agent or "",
                "referer": event.referer or "",
                "device_category": event.device_category or "",
                "browser_category": event.browser_category or "",
                "os_category": event.os_category or "",
            }
            # Redis Stream entry fields must be flat key-value pairs; cap length for bounded RAM
            await self._client.xadd(
                self._stream_name,
                {"data": json.dumps(payload)},
                maxlen=settings.ANALYTICS_STREAM_MAXLEN,
                approximate=True,
            )
        except (RedisError, ConnectionError, OSError) as exc:
            logger.error("Failed to publish click event to Redis Stream: %s", exc)
