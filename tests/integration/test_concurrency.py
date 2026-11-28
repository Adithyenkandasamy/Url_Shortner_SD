"""Concurrency and race condition tests."""

import asyncio
import pytest
from httpx import AsyncClient


class TestConcurrency:
    """Test suite for concurrent operations."""

    async def test_concurrent_alias_creation_conflict(self, client: AsyncClient):
        """Simultaneous creation with the exact same custom alias:
        exactly one must succeed (201) and others must conflict (409).
        """
        alias = "concurrent_race_alias"
        urls = [f"https://example.com/page-{i}" for i in range(5)]

        async def attempt_create(url: str):
            return await client.post(
                "/api/v1/urls",
                json={"long_url": url, "custom_alias": alias},
            )

        responses = await asyncio.gather(*(attempt_create(u) for u in urls))

        status_codes = [r.status_code for r in responses]
        assert status_codes.count(201) == 1, f"Expected exactly one 201, got {status_codes}"
        assert status_codes.count(409) == 4, f"Expected four 409s, got {status_codes}"

    async def test_concurrent_url_lookups(self, client: AsyncClient):
        """Concurrent lookups on the same short code should all succeed without errors."""
        create_resp = await client.post(
            "/api/v1/urls",
            json={"long_url": "https://example.com/concurrent-lookup-target"},
        )
        short_code = create_resp.json()["data"]["short_code"]

        async def lookup():
            return await client.get(f"/{short_code}", follow_redirects=False)

        responses = await asyncio.gather(*(lookup() for _ in range(20)))

        for r in responses:
            assert r.status_code == 302
            assert r.headers["Location"] == "https://example.com/concurrent-lookup-target"
