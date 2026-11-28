"""Unit tests for analytics device parsing and worker logic."""

from unittest.mock import AsyncMock, patch
from datetime import datetime, timezone
import json
import pytest
from app.infrastructure.events.analytics_worker import AnalyticsWorker, parse_device_info


class TestAnalyticsWorker:
    """Test suite for analytics parsing and background worker."""

    def test_parse_device_info_desktop(self):
        ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        device, browser, os = parse_device_info(ua)
        assert device == "Desktop"
        assert "Chrome" in browser
        assert "Windows" in os

    def test_parse_device_info_mobile(self):
        ua = "Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Mobile/15E148 Safari/604.1"
        device, browser, os = parse_device_info(ua)
        assert device == "Mobile"
        assert "Safari" in browser or "Mobile Safari" in browser
        assert "iOS" in os

    def test_parse_device_info_bot(self):
        ua = "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"
        device, browser, os = parse_device_info(ua)
        assert device == "Bot"

    def test_parse_device_info_none_or_empty(self):
        assert parse_device_info(None) == ("Unknown", "Unknown", "Unknown")
        assert parse_device_info("") == ("Unknown", "Unknown", "Unknown")

    async def test_worker_init_and_batch_processing(self):
        mock_redis = AsyncMock()
        worker = AnalyticsWorker(redis_client=mock_redis)

        # 1. Test init_consumer_group
        await worker.init_consumer_group()
        mock_redis.xgroup_create.assert_awaited_once()

        # 2. Test batch processing
        sample_event = {
            "event_id": "11111111-1111-1111-1111-111111111111",
            "short_code": "code123",
            "clicked_at": datetime.now(timezone.utc).isoformat(),
            "user_agent": "Mozilla/5.0 (Linux; Android 10) Chrome/80.0",
            "referer": "https://google.com",
        }
        mock_redis.xreadgroup.return_value = [
            (
                "url_shortener:click_events",
                [("entry-1", {"data": json.dumps(sample_event)})],
            )
        ]

        with patch.object(worker, "process_event_payload", new_callable=AsyncMock) as mock_process:
            processed = await worker.run_batch(count=10, block_ms=100)
            assert processed == 1
            mock_process.assert_awaited_once()
            mock_redis.xack.assert_awaited_once()

        worker.stop()
        assert worker._is_running is False
