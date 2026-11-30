"""URL management service."""

import json
from datetime import datetime, timezone
from app.core.config import settings
from app.core.logging import logger
from app.domain.entities.short_url import ShortURL
from app.domain.exceptions import (
    AliasAlreadyExistsError,
    InvalidURLError,
    LinkNotFoundError,
)
from app.domain.interfaces.cache_repository import CacheRepository
from app.domain.interfaces.id_generator import IDGenerator
from app.domain.interfaces.url_repository import URLRepository
from app.domain.value_objects import AliasValidator, URLValidator, generate_random_base62


def serialize_cached_url(url: ShortURL) -> str:
    """Serialize ShortURL for Redis storage."""
    return json.dumps({
        "id": url.id,
        "short_code": url.short_code,
        "long_url": url.long_url,
        "created_at": url.created_at.isoformat(),
        "updated_at": url.updated_at.isoformat(),
        "expires_at": url.expires_at.isoformat() if url.expires_at else None,
        "is_active": url.is_active,
    })


def deserialize_cached_url(data_str: str) -> ShortURL:
    """Deserialize ShortURL from Redis string."""
    data = json.loads(data_str)
    return ShortURL(
        id=data["id"],
        short_code=data["short_code"],
        long_url=data["long_url"],
        created_at=datetime.fromisoformat(data["created_at"]),
        updated_at=datetime.fromisoformat(data["updated_at"]),
        expires_at=datetime.fromisoformat(data["expires_at"]) if data.get("expires_at") else None,
        is_active=data["is_active"],
    )


class URLService:
    """Service handling URL creation, updates, deletions, and inspection."""

    def __init__(
        self,
        url_repo: URLRepository,
        cache_repo: CacheRepository,
        id_generator: IDGenerator,
    ) -> None:
        self._url_repo = url_repo
        self._cache_repo = cache_repo
        self._id_gen = id_generator

    async def create_url(
        self,
        long_url: str,
        custom_alias: str | None = None,
        expires_at: datetime | None = None,
    ) -> ShortURL:
        """Create a shortened URL."""
        # 1. Validate destination URL
        validated_long_url = URLValidator.validate(long_url)

        # 2. Validate expiration if provided
        now = datetime.now(timezone.utc)
        if expires_at is not None:
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=timezone.utc)
            if expires_at <= now:
                raise InvalidURLError("Expiration time must be in the future")

        # 3. Determine short code and ID
        entity_id = await self._id_gen.generate_id()
        if custom_alias is not None and custom_alias.strip():
            alias = AliasValidator.validate(custom_alias)
            if await self._url_repo.exists_by_code(alias):
                raise AliasAlreadyExistsError(f"The alias '{alias}' is already in use")
            short_code = alias
        else:
            short_code = await self._generate_unique_short_code()

        # 4. Construct domain entity
        url_entity = ShortURL(
            id=entity_id,
            short_code=short_code,
            long_url=validated_long_url,
            created_at=now,
            updated_at=now,
            expires_at=expires_at,
            is_active=True,
        )

        # 5. Save to database
        saved_url = await self._url_repo.save(url_entity)

        # 6. Populate cache
        cache_key = f"url:{saved_url.short_code}"
        ttl = self._calculate_ttl(saved_url.expires_at)
        await self._cache_repo.set(cache_key, serialize_cached_url(saved_url), ttl=ttl)

        # Clear negative cache if any
        await self._cache_repo.delete(f"url:miss:{saved_url.short_code}")

        return saved_url

    async def get_url(self, short_code: str) -> ShortURL:
        """Retrieve URL metadata by short code."""
        # Check cache first
        cache_key = f"url:{short_code}"
        cached = await self._cache_repo.get(cache_key)
        if cached:
            try:
                return deserialize_cached_url(cached)
            except Exception:
                logger.warning("Cache deserialization failed for %s, falling back to DB", short_code)

        # Fallback to DB
        url = await self._url_repo.get_by_code(short_code)
        if url is None:
            raise LinkNotFoundError(f"Short code '{short_code}' not found")

        # Repopulate cache
        ttl = self._calculate_ttl(url.expires_at)
        await self._cache_repo.set(cache_key, serialize_cached_url(url), ttl=ttl)

        return url

    async def update_url(
        self,
        short_code: str,
        long_url: str | None = None,
        expires_at: datetime | None = None,
        is_active: bool | None = None,
    ) -> ShortURL:
        """Update destination URL, expiration, or active status."""
        url = await self._url_repo.get_by_code(short_code)
        if url is None:
            raise LinkNotFoundError(f"Short code '{short_code}' not found")

        if long_url is not None:
            url.long_url = URLValidator.validate(long_url)

        if expires_at is not None:
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=timezone.utc)
            url.expires_at = expires_at

        if is_active is not None:
            url.is_active = is_active

        updated_url = await self._url_repo.update(url)

        # Invalidate and update cache
        cache_key = f"url:{short_code}"
        if updated_url.is_active and not updated_url.is_expired():
            ttl = self._calculate_ttl(updated_url.expires_at)
            await self._cache_repo.set(cache_key, serialize_cached_url(updated_url), ttl=ttl)
        else:
            await self._cache_repo.delete(cache_key)

        return updated_url

    async def delete_url(self, short_code: str) -> bool:
        """Delete URL and invalidate cache."""
        deleted = await self._url_repo.delete(short_code)
        if not deleted:
            raise LinkNotFoundError(f"Short code '{short_code}' not found")

        # Invalidate cache
        await self._cache_repo.delete(f"url:{short_code}")
        await self._cache_repo.delete(f"url:miss:{short_code}")

        return True

    def _calculate_ttl(self, expires_at: datetime | None) -> int:
        """Calculate cache TTL in seconds based on expiration time."""
        if expires_at is None:
            return settings.CACHE_DEFAULT_TTL

        now = datetime.now(timezone.utc)
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)

        remaining_seconds = int((expires_at - now).total_seconds())
        if remaining_seconds <= 0:
            return 1
        return min(remaining_seconds, settings.CACHE_DEFAULT_TTL)

    async def _generate_unique_short_code(self, length: int = 7, max_attempts: int = 5) -> str:
        """Generate a random Base62 short code that does not collide with existing codes."""
        for _ in range(max_attempts):
            candidate = generate_random_base62(length)
            if not await self._url_repo.exists_by_code(candidate):
                return candidate
        raise AliasAlreadyExistsError("Failed to generate a unique short code; please retry")
