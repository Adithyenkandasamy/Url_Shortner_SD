"""Redirect resolution service."""

from datetime import datetime, timezone
from app.core.config import settings
from app.core.logging import logger
from app.domain.entities.click_event import ClickEvent
from app.domain.entities.short_url import ShortURL
from app.domain.exceptions import (
    LinkDisabledError,
    LinkExpiredError,
    LinkNotFoundError,
)
from app.domain.interfaces.cache_repository import CacheRepository
from app.domain.interfaces.event_publisher import EventPublisher
from app.domain.interfaces.url_repository import URLRepository
from app.services.url_service import deserialize_cached_url, serialize_cached_url


class RedirectService:
    """Handles short-code resolution, cache lookups, and asynchronous analytics publishing."""

    def __init__(
        self,
        url_repo: URLRepository,
        cache_repo: CacheRepository,
        event_publisher: EventPublisher,
    ) -> None:
        self._url_repo = url_repo
        self._cache_repo = cache_repo
        self._publisher = event_publisher

    async def resolve(
        self,
        short_code: str,
        user_agent: str | None = None,
        referer: str | None = None,
    ) -> str:
        """Resolve short code to long URL.

        Args:
            short_code: The code to resolve.
            user_agent: Client user-agent string for analytics.
            referer: Client referer header for analytics.

        Returns:
            The destination long URL.

        Raises:
            LinkNotFoundError: If short code does not exist.
            LinkDisabledError: If short code has been deactivated.
            LinkExpiredError: If short code has expired.
        """
        cache_key = f"url:{short_code}"
        miss_key = f"url:miss:{short_code}"

        # 1. Check negative cache
        if await self._cache_repo.exists(miss_key):
            raise LinkNotFoundError(f"Short code '{short_code}' not found")

        # 2. Check URL cache
        url_entity: ShortURL | None = None
        cached_data = await self._cache_repo.get(cache_key)

        if cached_data:
            try:
                url_entity = deserialize_cached_url(cached_data)
            except Exception:
                logger.warning("Failed to deserialize cached URL for %s, falling back to DB", short_code)
                url_entity = None

        # 3. Cache Miss: Query Database
        if url_entity is None:
            url_entity = await self._url_repo.get_by_code(short_code)

            if url_entity is None:
                # Store negative cache to prevent cache penetration
                await self._cache_repo.set(miss_key, "1", ttl=settings.CACHE_NEGATIVE_TTL)
                raise LinkNotFoundError(f"Short code '{short_code}' not found")

            # Populate cache
            if url_entity.is_active and not url_entity.is_expired():
                remaining_ttl = self._calculate_ttl(url_entity.expires_at)
                await self._cache_repo.set(
                    cache_key, serialize_cached_url(url_entity), ttl=remaining_ttl
                )
                

        # 4. Validate Status and Expiry
        now = datetime.now(timezone.utc)
        if not url_entity.is_active:
            raise LinkDisabledError(f"Short code '{short_code}' is currently disabled")

        if url_entity.is_expired(now):
            # Invalidate cache since it's now expired
            await self._cache_repo.delete(cache_key)
            raise LinkExpiredError(f"Short code '{short_code}' expired at {url_entity.expires_at}")

        # 5. Asynchronously publish click event (non-blocking to redirect)
        event = ClickEvent(
            short_code=short_code,
            clicked_at=now,
            user_agent=user_agent,
            referer=referer,
        )
        try:
            await self._publisher.publish_click(event)
        except Exception as exc:
            logger.error("Failed to trigger click event publication: %s", exc)

        return url_entity.long_url

    def _calculate_ttl(self, expires_at: datetime | None) -> int:
        """Calculate cache TTL in seconds."""
        if expires_at is None:
            return settings.CACHE_DEFAULT_TTL

        now = datetime.now(timezone.utc)
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)

        diff = int((expires_at - now).total_seconds())
        return min(max(diff, 1), settings.CACHE_DEFAULT_TTL)
