"""Integration tests for health probes and analytics endpoints."""

from datetime import datetime, timezone
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from app.domain.entities.click_event import ClickEvent
from app.infrastructure.database.postgres_analytics_repository import PostgresAnalyticsRepository


class TestHealthAndAnalytics:
    """Test suite for health probes and stats endpoints."""

    async def test_root_endpoint(self, client: AsyncClient):
        response = await client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert data["docs_url"] == "/docs"
        assert data["ui_url"] == "/ui"
        assert "version" in data

    async def test_ui_page(self, client: AsyncClient):
        response = await client.get("/ui")
        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]
        assert "URL Shortener" in response.text

    async def test_healthz_liveness(self, client: AsyncClient):
        response = await client.get("/healthz")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert "timestamp" in data

    async def test_readyz_readiness(self, client: AsyncClient):
        response = await client.get("/readyz")
        # In this mock environment, readyz checks real postgres and redis which may or may not be up
        assert response.status_code in {200, 503}
        data = response.json()
        assert "dependencies" in data
        assert "database" in data["dependencies"]
        assert "redis" in data["dependencies"]

    async def test_analytics_stats_endpoint(
        self, client: AsyncClient, test_db_session: AsyncSession
    ):
        # 1. Create a URL
        create_resp = await client.post(
            "/api/v1/urls",
            json={"long_url": "https://example.com/analytics-target"},
        )
        short_code = create_resp.json()["data"]["short_code"]

        # 2. Record some simulated click events directly in DB
        analytics_repo = PostgresAnalyticsRepository(test_db_session)
        now = datetime.now(timezone.utc)
        await analytics_repo.record_click(
            ClickEvent(
                short_code=short_code,
                clicked_at=now,
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0",
                referer="https://google.com",
                device_category="Desktop",
                browser_category="Chrome",
                os_category="Windows",
            )
        )
        await analytics_repo.record_click(
            ClickEvent(
                short_code=short_code,
                clicked_at=now,
                user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) Safari/604.1",
                referer="https://twitter.com",
                device_category="Mobile",
                browser_category="Safari",
                os_category="iOS",
            )
        )
        await test_db_session.commit()

        # 3. Retrieve stats via API
        response = await client.get(f"/api/v1/urls/{short_code}/stats")
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        stats = data["data"]
        assert stats["short_code"] == short_code
        assert stats["total_clicks"] == 2
        assert len(stats["referrers"]) >= 2
        assert len(stats["devices"]) >= 2
        assert len(stats["browsers"]) >= 2

    async def test_analytics_stats_nonexistent_returns_404(self, client: AsyncClient):
        response = await client.get("/api/v1/urls/nonexistent/stats")
        assert response.status_code == 404
        data = response.json()
        assert data["error"]["code"] == "LINK_NOT_FOUND"

    async def test_readyz_healthy_dependencies(self, client: AsyncClient):
        from unittest.mock import AsyncMock, MagicMock, patch

        mock_session = AsyncMock()
        mock_session_cm = AsyncMock()
        mock_session_cm.__aenter__.return_value = mock_session
        mock_session_cm.__aexit__.return_value = False
        mock_factory = MagicMock(return_value=mock_session_cm)

        mock_redis = AsyncMock()
        mock_redis.ping.return_value = True

        with patch("app.api.v1.routes.health.get_session_factory", return_value=mock_factory), \
             patch("app.api.v1.routes.health.get_redis_client", return_value=mock_redis):
            response = await client.get("/readyz")
            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "ready"
            assert data["dependencies"]["database"] == "healthy"
            assert data["dependencies"]["redis"] == "healthy"
