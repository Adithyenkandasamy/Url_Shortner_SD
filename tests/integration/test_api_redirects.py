"""Integration tests for URL redirection."""

from datetime import datetime, timedelta, timezone
import pytest
from httpx import AsyncClient
from tests.conftest import InMemoryEventPublisher


class TestRedirectAPI:
    """Test suite for GET /{short_code} redirect endpoint."""

    async def test_redirect_success_302(
        self, client: AsyncClient, in_memory_publisher: InMemoryEventPublisher
    ):
        # Create a URL
        create_resp = await client.post(
            "/api/v1/urls",
            json={"long_url": "https://target-destination.org/article"},
        )
        short_code = create_resp.json()["data"]["short_code"]

        # Call GET /{short_code} with follow_redirects=False to inspect 302
        response = await client.get(
            f"/{short_code}",
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0",
                "Referer": "https://google.com/search",
            },
            follow_redirects=False,
        )

        assert response.status_code == 302
        assert response.headers["Location"] == "https://target-destination.org/article"

        # Verify click event was emitted
        assert len(in_memory_publisher.events) == 1
        event = in_memory_publisher.events[0]
        assert event.short_code == short_code
        assert event.referer == "https://google.com/search"

    async def test_redirect_nonexistent_returns_404(self, client: AsyncClient):
        response = await client.get("/not-found-xyz", follow_redirects=False)
        assert response.status_code == 404
        data = response.json()
        assert data["success"] is False
        assert data["error"]["code"] == "LINK_NOT_FOUND"

    async def test_redirect_expired_url_returns_404(self, client: AsyncClient):
        # Create with expiration in the near future, then patch to past
        past_time = (datetime.now(timezone.utc) - timedelta(minutes=10)).isoformat()
        create_resp = await client.post(
            "/api/v1/urls",
            json={"long_url": "https://example.com/soon-expired"},
        )
        short_code = create_resp.json()["data"]["short_code"]

        await client.patch(
            f"/api/v1/urls/{short_code}",
            json={"expires_at": past_time},
        )

        # Attempt to redirect
        response = await client.get(f"/{short_code}", follow_redirects=False)
        assert response.status_code == 404
        data = response.json()
        assert data["error"]["code"] == "LINK_EXPIRED"

    async def test_redirect_disabled_url_returns_404(self, client: AsyncClient):
        create_resp = await client.post(
            "/api/v1/urls",
            json={"long_url": "https://example.com/disabled-link"},
        )
        short_code = create_resp.json()["data"]["short_code"]

        await client.patch(
            f"/api/v1/urls/{short_code}",
            json={"is_active": False},
        )

        response = await client.get(f"/{short_code}", follow_redirects=False)
        assert response.status_code == 404
        data = response.json()
        assert data["error"]["code"] == "LINK_DISABLED"
