"""Application lifespan management."""

import asyncio
from contextlib import asynccontextmanager
from collections.abc import AsyncGenerator
from fastapi import FastAPI
from app.core.config import settings
from app.core.logging import logger, setup_logging
from app.infrastructure.cache.redis_cache_repository import close_redis_client
from app.infrastructure.database.session import close_db_engine
from app.infrastructure.events.analytics_worker import AnalyticsWorker


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Handle application startup and graceful shutdown."""
    setup_logging(debug=settings.DEBUG)
    logger.info("Starting up %s v%s in %s mode", settings.PROJECT_NAME, settings.VERSION, settings.APP_ENV)

    # Start Analytics Worker in background task (disabled when running dedicated worker pods)
    worker: AnalyticsWorker | None = None
    worker_task: asyncio.Task | None = None
    if settings.ENABLE_EMBEDDED_WORKER:
        worker = AnalyticsWorker()
        try:
            worker_task = asyncio.create_task(worker.start())
        except Exception as exc:
            logger.warning("Could not launch background AnalyticsWorker: %s", exc)

    yield

    # Graceful shutdown
    logger.info("Shutting down %s...", settings.PROJECT_NAME)
    if worker_task is not None and worker is not None:
        worker.stop()
        worker_task.cancel()
        try:
            await asyncio.wait_for(worker_task, timeout=3.0)
        except (asyncio.CancelledError, asyncio.TimeoutError):
            pass

    await close_redis_client()
    await close_db_engine()
    logger.info("Shutdown complete.")
