"""Cache Repository interface."""

from abc import ABC, abstractmethod


class CacheRepository(ABC):
    """Abstract interface for cache operations."""

    @abstractmethod
    async def get(self, key: str) -> str | None:
        """Retrieve a cached string value by key."""
        pass

    @abstractmethod
    async def set(self, key: str, value: str, ttl: int | None = None) -> bool:
        """Store a string value in cache with optional TTL in seconds."""
        pass

    @abstractmethod
    async def delete(self, key: str) -> bool:
        """Remove a key from cache."""
        pass

    @abstractmethod
    async def exists(self, key: str) -> bool:
        """Check if a key exists in cache."""
        pass
