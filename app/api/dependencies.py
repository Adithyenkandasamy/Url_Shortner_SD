"""FastAPI dependency injection providers."""

import time
from typing import Annotated
from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession
from redis.asyncio import Redis

from app.core.config import settings
from app.core.logging import logger
from app.domain.exceptions import RateLimitExceededError
from app.domain.interfaces.analytics_repository import AnalyticsRepository
from app.domain.interfaces.cache_repository import CacheRepository
from app.domain.interfaces.event_publisher import EventPublisher
from app.domain.interfaces.id_generator import IDGenerator
from app.domain.interfaces.url_repository import URLRepository
from app.infrastructure.cache.redis_cache_repository import (
    RedisCacheRepository,
    get_redis_client,
)
from app.infrastructure.database.postgres_analytics_repository import PostgresAnalyticsRepository
from app.infrastructure.database.postgres_url_repository import PostgresURLRepository
from app.infrastructure.database.session import get_db_session
from app.infrastructure.events.redis_event_publisher import RedisStreamEventPublisher
from app.infrastructure.id_generation.sequence_id_generator import SequenceIDGenerator
from app.services.analytics_service import AnalyticsService
from app.services.redirect_service import RedirectService
from app.services.url_service import URLService


def get_cache_repository() -> CacheRepository:
    """Dependency for CacheRepository."""
    return RedisCacheRepository(get_redis_client())


def get_url_repository(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> URLRepository:
    """Dependency for URLRepository."""
    return PostgresURLRepository(session)


def get_id_generator(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> IDGenerator:
    """Dependency for IDGenerator."""
    return SequenceIDGenerator(session)


def get_event_publisher() -> EventPublisher:
    """Dependency for EventPublisher."""
    return RedisStreamEventPublisher(get_redis_client())


def get_analytics_repository(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AnalyticsRepository:
    """Dependency for AnalyticsRepository."""
    return PostgresAnalyticsRepository(session)


def get_url_service(
    url_repo: Annotated[URLRepository, Depends(get_url_repository)],
    cache_repo: Annotated[CacheRepository, Depends(get_cache_repository)],
    id_gen: Annotated[IDGenerator, Depends(get_id_generator)],
) -> URLService:
    """Dependency for URLService."""
    return URLService(url_repo, cache_repo, id_gen)


def get_redirect_service(
    url_repo: Annotated[URLRepository, Depends(get_url_repository)],
    cache_repo: Annotated[CacheRepository, Depends(get_cache_repository)],
    publisher: Annotated[EventPublisher, Depends(get_event_publisher)],
) -> RedirectService:
    """Dependency for RedirectService."""
    return RedirectService(url_repo, cache_repo, publisher)


def get_analytics_service(
    analytics_repo: Annotated[AnalyticsRepository, Depends(get_analytics_repository)],
    url_repo: Annotated[URLRepository, Depends(get_url_repository)],
) -> AnalyticsService:
    """Dependency for AnalyticsService."""
    return AnalyticsService(analytics_repo, url_repo)


async def check_rate_limit(request: Request) -> None:
    """Redis-backed sliding window rate limiter."""
    if not settings.RATE_LIMIT_ENABLED:
        return

    client_ip = request.client.host if request.client else "unknown"
    key = f"rate_limit:{client_ip}"
    redis_client: Redis = get_redis_client()

    now = time.time()
    window_start = now - settings.RATE_LIMIT_WINDOW_SECONDS

    try:
        pipe = redis_client.pipeline()
        # Remove old requests
        pipe.zremrangebyscore(key, 0, window_start)
        # Add current request
        pipe.zadd(key, {str(now): now})
        # Count requests in window
        pipe.zcard(key)
        # Set expire
        pipe.expire(key, settings.RATE_LIMIT_WINDOW_SECONDS)
        results = await pipe.execute()

        current_count = results[2]
        if current_count > settings.RATE_LIMIT_REQUESTS:
            logger.warning("Rate limit exceeded for IP: %s (count: %d)", client_ip, current_count)
            raise RateLimitExceededError("Rate limit exceeded. Please try again later.")
    except RateLimitExceededError:
        raise
    except Exception as exc:
        # In case Redis is down, fail open so rate limiter does not crash requests
        logger.warning("Rate limit check failed gracefully: %s", exc)
