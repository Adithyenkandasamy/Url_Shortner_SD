"""Health check endpoints (liveness and readiness)."""

import asyncio
from datetime import datetime, timezone
from fastapi import APIRouter, Response, status
from sqlalchemy import text
from app.core.config import settings
from app.infrastructure.database.session import get_session_factory
from app.infrastructure.cache.redis_cache_repository import get_redis_client

router = APIRouter(tags=["Health"])


@router.get(
    "/healthz",
    status_code=status.HTTP_200_OK,
    summary="Liveness probe",
)
async def liveness() -> dict:
    """Check if the application process is running."""
    return {
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get(
    "/readyz",
    summary="Readiness probe",
)
async def readiness(response: Response) -> dict:
    """Check if dependencies (PostgreSQL and Redis) are operational."""
    db_status = "unhealthy"
    redis_status = "unhealthy"

    # 1. Check PostgreSQL
    try:
        session_factory = get_session_factory()
        async with session_factory() as session:
            await asyncio.wait_for(
                session.execute(text("SELECT 1")),
                timeout=settings.HEALTH_CHECK_TIMEOUT_SECONDS,
            )
        db_status = "healthy"
    except Exception as exc:
        db_status = f"unhealthy: {exc}"

    # 2. Check Redis
    try:
        client = get_redis_client()
        pong = await asyncio.wait_for(
            client.ping(),
            timeout=settings.HEALTH_CHECK_TIMEOUT_SECONDS,
        )
        if pong:
            redis_status = "healthy"
    except Exception as exc:
        redis_status = f"unhealthy: {exc}"

    is_ready = db_status == "healthy" and redis_status == "healthy"
    if not is_ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return {
        "status": "ready" if is_ready else "not_ready",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "dependencies": {
            "database": db_status,
            "redis": redis_status,
        },
    }
