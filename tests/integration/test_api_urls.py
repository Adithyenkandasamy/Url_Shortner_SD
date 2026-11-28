"""Integration tests for URL management API endpoints."""

from datetime import datetime, timedelta, timezone
import pytest
from httpx import AsyncClient


class TestURLAPI:
    """Test suite for /api/v1/urls endpoints."""

    async def test_create_url_automatic_base62(self, client: AsyncClient):
        response = await client.post(
            "/api/v1/urls",
            json={"long_url": "https://example.com/products/item-1"},
        )
        assert response.status_code == 201
        data = response.json()
        assert data["success"] is True
        assert "short_code" in data["data"]
        assert len(data["data"]["short_code"]) >= 1
        assert data["data"]["long_url"] == "https://example.com/products/item-1"
        assert data["data"]["short_url"].endswith(data["data"]["short_code"])

    async def test_create_url_custom_alias(self, client: AsyncClient):
        response = await client.post(
            "/api/v1/urls",
            json={
                "long_url": "https://example.com/promo",
                "custom_alias": "black-friday_2026",
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["success"] is True
        assert data["data"]["short_code"] == "black-friday_2026"
        assert data["data"]["long_url"] == "https://example.com/promo"

    async def test_create_url_duplicate_alias_returns_409(self, client: AsyncClient):
        # 1. Create first time
        resp1 = await client.post(
            "/api/v1/urls",
            json={
                "long_url": "https://example.com/one",
                "custom_alias": "unique_alias_1",
            },
        )
        assert resp1.status_code == 201

        # 2. Attempt duplicate alias
        resp2 = await client.post(
            "/api/v1/urls",
            json={
                "long_url": "https://example.com/two",
                "custom_alias": "unique_alias_1",
            },
        )
        assert resp2.status_code == 409
        data = resp2.json()
        assert data["success"] is False
        assert data["error"]["code"] == "ALIAS_EXISTS"

    async def test_create_url_invalid_destination_returns_422(self, client: AsyncClient):
        response = await client.post(
            "/api/v1/urls",
            json={"long_url": "javascript:alert(1)"},
        )
        assert response.status_code == 422
        data = response.json()
        assert data["success"] is False
        assert data["error"]["code"] == "INVALID_URL"

    async def test_create_url_reserved_alias_returns_422(self, client: AsyncClient):
        response = await client.post(
            "/api/v1/urls",
            json={
                "long_url": "https://example.com/admin-panel",
                "custom_alias": "admin",
            },
        )
        assert response.status_code == 422
        data = response.json()
        assert data["success"] is False
        assert data["error"]["code"] == "INVALID_ALIAS"

    async def test_get_url_metadata(self, client: AsyncClient):
        # Create URL
        create_resp = await client.post(
            "/api/v1/urls",
            json={"long_url": "https://example.com/metadata-test"},
        )
        short_code = create_resp.json()["data"]["short_code"]

        # Retrieve URL
        get_resp = await client.get(f"/api/v1/urls/{short_code}")
        assert get_resp.status_code == 200
        data = get_resp.json()
        assert data["success"] is True
        assert data["data"]["short_code"] == short_code
        assert data["data"]["long_url"] == "https://example.com/metadata-test"

    async def test_get_nonexistent_url_returns_404(self, client: AsyncClient):
        response = await client.get("/api/v1/urls/doesnotexist")
        assert response.status_code == 404
        data = response.json()
        assert data["success"] is False
        assert data["error"]["code"] == "LINK_NOT_FOUND"

    async def test_update_url(self, client: AsyncClient):
        create_resp = await client.post(
            "/api/v1/urls",
            json={"long_url": "https://example.com/old"},
        )
        short_code = create_resp.json()["data"]["short_code"]

        future_time = (datetime.now(timezone.utc) + timedelta(days=10)).isoformat()
        patch_resp = await client.patch(
            f"/api/v1/urls/{short_code}",
            json={
                "long_url": "https://example.com/new",
                "is_active": False,
                "expires_at": future_time,
            },
        )
        assert patch_resp.status_code == 200
        data = patch_resp.json()
        assert data["success"] is True
        assert data["data"]["long_url"] == "https://example.com/new"
        assert data["data"]["is_active"] is False
        assert data["data"]["expires_at"] is not None

    async def test_delete_url(self, client: AsyncClient):
        create_resp = await client.post(
            "/api/v1/urls",
            json={"long_url": "https://example.com/to-delete"},
        )
        short_code = create_resp.json()["data"]["short_code"]

        delete_resp = await client.delete(f"/api/v1/urls/{short_code}")
        assert delete_resp.status_code == 200
        assert delete_resp.json()["success"] is True

        # Subsequent retrieval must return 404
        get_resp = await client.get(f"/api/v1/urls/{short_code}")
        assert get_resp.status_code == 404
