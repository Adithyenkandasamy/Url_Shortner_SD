"""Redis implementation of CacheRepository with graceful failure handling."""

from redis.asyncio import Redis, from_url
from redis.asyncio.cluster import RedisCluster
from redis.exceptions import RedisError
from app.core.config import settings
from app.core.logging import logger
from app.domain.interfaces.cache_repository import CacheRepository

_redis_client: Redis | RedisCluster | None = None


def get_redis_client() -> Redis | RedisCluster:
    """Get or create singleton Redis (or RedisCluster) client."""
    global _redis_client
    if _redis_client is None:
        if settings.REDIS_CLUSTER_MODE:
            _redis_client = RedisCluster.from_url(
                settings.REDIS_URL,
                decode_responses=True,
                socket_timeout=2.0,
                socket_connect_timeout=2.0,
            )
        else:
            _redis_client = from_url(
                settings.REDIS_URL,
                decode_responses=True,
                socket_timeout=2.0,
                socket_connect_timeout=2.0,
            )
    return _redis_client


async def close_redis_client() -> None:
    """Close Redis connection."""
    global _redis_client
    if _redis_client is not None:
        await _redis_client.aclose()
        _redis_client = None


class RedisCacheRepository(CacheRepository):
    """Cache repository backed by Redis with resilient failure degradation."""

    def __init__(self, client: Redis | None = None) -> None:
        self._client = client or get_redis_client()

    async def get(self, key: str) -> str | None:
        """Retrieve key value from Redis. Returns None on cache miss or Redis error."""
        try:
            return await self._client.get(key)
        except (RedisError, ConnectionError, OSError) as exc:
            logger.warning("Redis GET error for key '%s': %s (degrading to DB)", key, exc)
            return None

    async def set(self, key: str, value: str, ttl: int | None = None) -> bool:
        """Store key value in Redis with optional TTL in seconds. Returns False on failure."""
        try:
            if ttl is not None and ttl > 0:
                await self._client.set(key, value, ex=ttl)
            else:
                await self._client.set(key, value)
            return True
        except (RedisError, ConnectionError, OSError) as exc:
            logger.warning("Redis SET error for key '%s': %s", key, exc)
            return False

    async def delete(self, key: str) -> bool:
        """Remove key from Redis. Returns False on failure."""
        try:
            deleted_count = await self._client.delete(key)
            return deleted_count > 0
        except (RedisError, ConnectionError, OSError) as exc:
            logger.warning("Redis DELETE error for key '%s': %s", key, exc)
            return False

    async def exists(self, key: str) -> bool:
        """Check if key exists in Redis."""
        try:
            return bool(await self._client.exists(key))
        except (RedisError, ConnectionError, OSError) as exc:
            logger.warning("Redis EXISTS error for key '%s': %s", key, exc)
            return False
