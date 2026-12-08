"""Background worker that consumes click events and persists analytics."""

import asyncio
import json
import os
import signal
from datetime import datetime
from user_agents import parse as parse_user_agent
from redis.asyncio import Redis
from redis.exceptions import RedisError
from app.core.config import settings
from app.core.logging import logger, setup_logging
from app.domain.entities.click_event import ClickEvent
from app.infrastructure.cache.redis_cache_repository import close_redis_client, get_redis_client
from app.infrastructure.database.session import close_db_engine, get_session_factory
from app.infrastructure.database.postgres_analytics_repository import PostgresAnalyticsRepository


def parse_device_info(ua_string: str | None) -> tuple[str, str, str]:
    """Extract (device_category, browser_category, os_category) from user agent."""
    if not ua_string:
        return ("Unknown", "Unknown", "Unknown")

    try:
        parsed = parse_user_agent(ua_string)

        if parsed.is_bot:
            device = "Bot"
        elif parsed.is_mobile:
            device = "Mobile"
        elif parsed.is_tablet:
            device = "Tablet"
        elif parsed.is_pc:
            device = "Desktop"
        else:
            device = "Other"

        browser = parsed.browser.family or "Unknown"
        os_cat = parsed.os.family or "Unknown"

        return (device, browser, os_cat)
    except Exception:
        return ("Unknown", "Unknown", "Unknown")


class AnalyticsWorker:
    """Asynchronous background worker consuming click events from Redis Streams."""

    def __init__(
        self,
        redis_client: Redis | None = None,
        stream_name: str | None = None,
        group_name: str | None = None,
        consumer_name: str | None = None,
    ) -> None:
        self._redis = redis_client or get_redis_client()
        self._stream_name = stream_name or settings.ANALYTICS_STREAM_NAME
        self._group_name = group_name or settings.ANALYTICS_CONSUMER_GROUP
        self._consumer_name = consumer_name or os.getenv("HOSTNAME", "worker-1")
        self._is_running = False

    async def init_consumer_group(self) -> None:
        """Create consumer group if it does not already exist."""
        try:
            await self._redis.xgroup_create(
                name=self._stream_name,
                groupname=self._group_name,
                id="0",
                mkstream=True,
            )
        except RedisError as exc:
            # BusyGroupError is normal if group already exists
            if "BUSYGROUP" not in str(exc):
                logger.warning("Could not create Redis stream consumer group: %s", exc)

    async def process_event_payload(self, raw_data: str) -> None:
        """Parse raw payload and persist to database."""
        data = json.loads(raw_data)
        device, browser, os_cat = parse_device_info(data.get("user_agent"))

        event = ClickEvent(
            event_id=data["event_id"],
            short_code=data["short_code"],
            clicked_at=datetime.fromisoformat(data["clicked_at"]),
            user_agent=data.get("user_agent"),
            referer=data.get("referer"),
            device_category=device,
            browser_category=browser,
            os_category=os_cat,
        )

        session_factory = get_session_factory()
        async with session_factory() as session:
            repo = PostgresAnalyticsRepository(session)
            await repo.record_click(event)
            await session.commit()

    async def run_batch(self, count: int = 50, block_ms: int = 1000) -> int:
        """Read and process a batch of events from Redis Stream. Returns processed count."""
        try:
            streams = await self._redis.xreadgroup(
                groupname=self._group_name,
                consumername=self._consumer_name,
                streams={self._stream_name: ">"},
                count=count,
                block=block_ms,
            )
            if not streams:
                return 0

            processed = 0
            for stream, entries in streams:
                for entry_id, fields in entries:
                    raw_data = fields.get("data")
                    if raw_data:
                        try:
                            await self.process_event_payload(raw_data)
                            await self._redis.xack(self._stream_name, self._group_name, entry_id)
                            processed += 1
                        except Exception as exc:
                            logger.error("Failed to process click event %s: %s", entry_id, exc)

            return processed
        except (RedisError, ConnectionError, OSError) as exc:
            # Idle stream timeout is expected when no new events arrive in the polling window
            if "timeout" in str(exc).lower():
                return 0
            logger.warning("Redis stream read error in worker: %s", exc)
            return 0

    async def start(self) -> None:
        """Main worker loop."""
        self._is_running = True
        await self.init_consumer_group()
        logger.info("AnalyticsWorker started for stream: %s", self._stream_name)

        while self._is_running:
            try:
                await self.run_batch(count=20, block_ms=1000)
            except asyncio.CancelledError:
                logger.info("AnalyticsWorker received cancellation.")
                break
            except Exception as exc:
                logger.error("Unexpected error in AnalyticsWorker: %s", exc)
                await asyncio.sleep(1)

        self._is_running = False

    def stop(self) -> None:
        """Signal worker to stop."""
        self._is_running = False


async def run_standalone_worker() -> None:
    """Run AnalyticsWorker as a standalone process (for dedicated K8s worker pods)."""
    setup_logging(debug=settings.DEBUG)
    worker = AnalyticsWorker()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, worker.stop)
    try:
        await worker.start()
    finally:
        await close_redis_client()
        await close_db_engine()


if __name__ == "__main__":  # pragma: no cover
    asyncio.run(run_standalone_worker())
