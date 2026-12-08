"""Unit tests for analytics device parsing and worker logic."""

from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timezone
import asyncio
import json
import pytest
from redis.exceptions import RedisError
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

    async def test_standalone_worker_uses_hostname_and_cleans_up(self):
        from app.infrastructure.events import analytics_worker as aw_mod

        mock_redis = AsyncMock()
        with patch.dict("os.environ", {"HOSTNAME": "worker-pod-abc"}):
            w = AnalyticsWorker(redis_client=mock_redis)
            assert w._consumer_name == "worker-pod-abc"

        with patch.object(aw_mod, "AnalyticsWorker") as mock_cls, \
             patch.object(aw_mod, "close_redis_client", new_callable=AsyncMock) as mock_close_redis, \
             patch.object(aw_mod, "close_db_engine", new_callable=AsyncMock) as mock_close_db:
            mock_cls.return_value.start = AsyncMock()
            mock_cls.return_value.stop = MagicMock()
            await aw_mod.run_standalone_worker()
            mock_close_redis.assert_awaited_once()
            mock_close_db.assert_awaited_once()

    def test_parse_device_info_tablet_other_and_exception(self):
        tablet_ua = "Mozilla/5.0 (iPad; CPU OS 16_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Mobile/15E148 Safari/604.1"
        device, _, _ = parse_device_info(tablet_ua)
        assert device == "Tablet"

        # Non-PC, non-mobile, non-tablet, non-bot UA falls into "Other"
        device_other, _, _ = parse_device_info("curl/8.0.1")
        assert device_other == "Other"

        with patch("app.infrastructure.events.analytics_worker.parse_user_agent", side_effect=RuntimeError("boom")):
            assert parse_device_info("anything") == ("Unknown", "Unknown", "Unknown")

    async def test_worker_init_consumer_group_errors(self):
        mock_redis = AsyncMock()
        worker = AnalyticsWorker(redis_client=mock_redis)

        mock_redis.xgroup_create.side_effect = RedisError("BUSYGROUP Consumer Group name already exists")
        await worker.init_consumer_group()  # Should not raise

        mock_redis.xgroup_create.side_effect = RedisError("Connection refused")
        await worker.init_consumer_group()  # Logs warning, should not raise

    async def test_process_event_payload_persists_and_commits(self):
        mock_redis = AsyncMock()
        worker = AnalyticsWorker(redis_client=mock_redis)

        mock_session = AsyncMock()
        mock_session_cm = AsyncMock()
        mock_session_cm.__aenter__.return_value = mock_session
        mock_session_cm.__aexit__.return_value = False
        mock_factory = MagicMock(return_value=mock_session_cm)

        payload = json.dumps({
            "event_id": "22222222-2222-2222-2222-222222222222",
            "short_code": "abc123",
            "clicked_at": datetime.now(timezone.utc).isoformat(),
            "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0",
            "referer": "https://example.com",
        })

        with patch("app.infrastructure.events.analytics_worker.get_session_factory", return_value=mock_factory), \
             patch("app.infrastructure.events.analytics_worker.PostgresAnalyticsRepository") as mock_repo_cls:
            mock_repo = mock_repo_cls.return_value
            mock_repo.record_click = AsyncMock()

            await worker.process_event_payload(payload)

            mock_repo.record_click.assert_awaited_once()
            mock_session.commit.assert_awaited_once()

    async def test_run_batch_edge_cases(self):
        mock_redis = AsyncMock()
        worker = AnalyticsWorker(redis_client=mock_redis)

        # Empty stream
        mock_redis.xreadgroup.return_value = []
        assert await worker.run_batch() == 0

        # Processing exception does not ack
        mock_redis.xreadgroup.return_value = [("stream", [("id-1", {"data": "{}"})])]
        with patch.object(worker, "process_event_payload", side_effect=ValueError("bad")):
            assert await worker.run_batch() == 0
            mock_redis.xack.assert_not_awaited()

        # Timeout RedisError vs generic RedisError
        mock_redis.xreadgroup.side_effect = RedisError("Timeout reading from socket")
        assert await worker.run_batch() == 0

        mock_redis.xreadgroup.side_effect = RedisError("Connection reset")
        assert await worker.run_batch() == 0

    async def test_worker_start_handles_errors_and_cancellation(self):
        mock_redis = AsyncMock()
        worker = AnalyticsWorker(redis_client=mock_redis)
        worker.init_consumer_group = AsyncMock()

        call_count = 0

        async def fake_run_batch(**kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise RuntimeError("transient")
            raise asyncio.CancelledError()

        worker.run_batch = fake_run_batch
        with patch("app.infrastructure.events.analytics_worker.asyncio.sleep", new_callable=AsyncMock):
            await worker.start()

        assert worker._is_running is False

    async def test_standalone_worker_uses_hostname_and_cleans_up(self):
        from app.infrastructure.events import analytics_worker as aw_mod

        mock_redis = AsyncMock()
        with patch.dict("os.environ", {"HOSTNAME": "worker-pod-abc"}):
            w = AnalyticsWorker(redis_client=mock_redis)
            assert w._consumer_name == "worker-pod-abc"

        with patch.object(aw_mod, "AnalyticsWorker") as mock_cls, \
             patch.object(aw_mod, "close_redis_client", new_callable=AsyncMock) as mock_close_redis, \
             patch.object(aw_mod, "close_db_engine", new_callable=AsyncMock) as mock_close_db:
            mock_cls.return_value.start = AsyncMock()
            mock_cls.return_value.stop = MagicMock()
            await aw_mod.run_standalone_worker()
            mock_close_redis.assert_awaited_once()
            mock_close_db.assert_awaited_once()
