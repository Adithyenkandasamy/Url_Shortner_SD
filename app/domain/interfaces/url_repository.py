"""URL Repository interface."""

from abc import ABC, abstractmethod
from app.domain.entities.short_url import ShortURL


class URLRepository(ABC):
    """Abstract interface for ShortURL persistent storage."""

    @abstractmethod
    async def save(self, url: ShortURL) -> ShortURL:
        """Persist a new ShortURL entity."""
        pass

    @abstractmethod
    async def get_by_code(self, short_code: str) -> ShortURL | None:
        """Retrieve a ShortURL entity by its unique short code."""
        pass

    @abstractmethod
    async def update(self, url: ShortURL) -> ShortURL:
        """Update an existing ShortURL entity."""
        pass

    @abstractmethod
    async def delete(self, short_code: str) -> bool:
        """Delete a ShortURL by its short code. Returns True if deleted."""
        pass

    @abstractmethod
    async def exists_by_code(self, short_code: str) -> bool:
        """Check if a short code already exists in storage."""
        pass
