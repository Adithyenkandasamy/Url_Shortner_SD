"""Unit tests for URLService."""

from datetime import datetime, timedelta, timezone
import pytest
from app.domain.entities.short_url import ShortURL
from app.domain.exceptions import (
    AliasAlreadyExistsError,
    InvalidAliasError,
    InvalidURLError,
    LinkNotFoundError,
)
from app.domain.interfaces.id_generator import IDGenerator
from app.domain.interfaces.url_repository import URLRepository
from app.services.url_service import URLService
from tests.conftest import InMemoryCacheRepository


class MockIDGenerator(IDGenerator):
    def __init__(self, start_id: int = 100) -> None:
        self.current = start_id

    async def generate_id(self) -> int:
        self.current += 1
        return self.current


class MockURLRepository(URLRepository):
    def __init__(self) -> None:
        self.urls: dict[str, ShortURL] = {}

    async def save(self, url: ShortURL) -> ShortURL:
        if url.short_code in self.urls:
            raise AliasAlreadyExistsError(f"Code {url.short_code} already exists")
        self.urls[url.short_code] = url
        return url

    async def get_by_code(self, short_code: str) -> ShortURL | None:
        return self.urls.get(short_code)

    async def update(self, url: ShortURL) -> ShortURL:
        if url.short_code not in self.urls:
            raise LinkNotFoundError("Not found")
        self.urls[url.short_code] = url
        return url

    async def delete(self, short_code: str) -> bool:
        if short_code in self.urls:
            del self.urls[short_code]
            return True
        return False

    async def exists_by_code(self, short_code: str) -> bool:
        return short_code in self.urls


@pytest.fixture
def url_service() -> tuple[URLService, MockURLRepository, InMemoryCacheRepository]:
    repo = MockURLRepository()
    cache = InMemoryCacheRepository()
    id_gen = MockIDGenerator(100)
    service = URLService(repo, cache, id_gen)
    return service, repo, cache


class TestURLService:
    """Test suite for URLService business logic."""

    async def test_create_url_automatic_allocation(self, url_service):
        service, repo, cache = url_service
        url = await service.create_url("https://example.com/test")

        assert url.short_code == "1D"  # 101 encoded in Base62
        assert url.long_url == "https://example.com/test"
        assert url.is_active is True
        assert url.expires_at is None

        # Verify cached
        cached = await cache.get(f"url:{url.short_code}")
        assert cached is not None
        assert "https://example.com/test" in cached

    async def test_create_url_custom_alias(self, url_service):
        service, repo, cache = url_service
        url = await service.create_url(
            "https://example.com/custom",
            custom_alias="my-link_1",
        )

        assert url.short_code == "my-link_1"
        assert url.long_url == "https://example.com/custom"

    async def test_create_url_duplicate_alias_raises_error(self, url_service):
        service, repo, cache = url_service
        await service.create_url("https://example.com/1", custom_alias="duplicate-alias")

        with pytest.raises(AliasAlreadyExistsError):
            await service.create_url("https://example.com/2", custom_alias="duplicate-alias")

    async def test_create_url_invalid_destination_raises_error(self, url_service):
        service, repo, cache = url_service
        with pytest.raises(InvalidURLError):
            await service.create_url("ftp://invalid.com")

    async def test_create_url_past_expiration_raises_error(self, url_service):
        service, repo, cache = url_service
        past = datetime.now(timezone.utc) - timedelta(days=1)
        with pytest.raises(InvalidURLError, match="future"):
            await service.create_url("https://example.com", expires_at=past)

    async def test_get_url_cache_hit_and_miss(self, url_service):
        service, repo, cache = url_service
        created = await service.create_url("https://example.com/get")

        # 1. Fetch via cache hit
        retrieved1 = await service.get_url(created.short_code)
        assert retrieved1.long_url == created.long_url

        # 2. Clear cache and fetch via DB fallback (cache miss)
        await cache.delete(f"url:{created.short_code}")
        retrieved2 = await service.get_url(created.short_code)
        assert retrieved2.long_url == created.long_url

        # Check that cache was repopulated
        assert await cache.get(f"url:{created.short_code}") is not None

    async def test_get_url_not_found_raises_error(self, url_service):
        service, repo, cache = url_service
        with pytest.raises(LinkNotFoundError):
            await service.get_url("nonexistent")

    async def test_update_url(self, url_service):
        service, repo, cache = url_service
        created = await service.create_url("https://example.com/initial")

        future = datetime.now(timezone.utc) + timedelta(days=30)
        updated = await service.update_url(
            short_code=created.short_code,
            long_url="https://example.com/updated",
            expires_at=future,
            is_active=False,
        )

        assert updated.long_url == "https://example.com/updated"
        assert updated.is_active is False
        assert updated.expires_at == future

        # Deactivated URL should be removed from cache
        assert await cache.get(f"url:{created.short_code}") is None

    async def test_delete_url(self, url_service):
        service, repo, cache = url_service
        created = await service.create_url("https://example.com/delete-me")

        assert await service.delete_url(created.short_code) is True
        assert await cache.get(f"url:{created.short_code}") is None

        with pytest.raises(LinkNotFoundError):
            await service.get_url(created.short_code)
