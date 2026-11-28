"""Unit tests for domain entities."""

from datetime import datetime, timedelta, timezone
from app.domain.entities.short_url import ShortURL
from app.domain.entities.click_event import ClickEvent


class TestEntities:
    """Test suite for ShortURL and ClickEvent entities."""

    def test_short_url_not_expired_when_no_expiry(self):
        now = datetime.now(timezone.utc)
        url = ShortURL(
            id=1,
            short_code="test1",
            long_url="https://example.com",
            created_at=now,
            updated_at=now,
            expires_at=None,
            is_active=True
        )
        assert not url.is_expired()
        assert url.can_redirect()

    def test_short_url_expiry_logic(self):
        now = datetime.now(timezone.utc)
        future = now + timedelta(hours=1)
        past = now - timedelta(hours=1)

        valid_url = ShortURL(
            id=2,
            short_code="valid",
            long_url="https://example.com",
            created_at=now,
            updated_at=now,
            expires_at=future,
            is_active=True
        )
        assert not valid_url.is_expired(now)
        assert valid_url.can_redirect(now)

        expired_url = ShortURL(
            id=3,
            short_code="expired",
            long_url="https://example.com",
            created_at=now,
            updated_at=now,
            expires_at=past,
            is_active=True
        )
        assert expired_url.is_expired(now)
        assert not expired_url.can_redirect(now)

    def test_short_url_disabled_logic(self):
        now = datetime.now(timezone.utc)
        disabled_url = ShortURL(
            id=4,
            short_code="disabled",
            long_url="https://example.com",
            created_at=now,
            updated_at=now,
            expires_at=None,
            is_active=False
        )
        assert not disabled_url.is_expired(now)
        assert not disabled_url.can_redirect(now)

    def test_click_event_defaults(self):
        now = datetime.now(timezone.utc)
        event = ClickEvent(
            short_code="abc123",
            clicked_at=now,
            user_agent="Mozilla/5.0",
            referer="https://google.com"
        )
        assert event.event_id is not None
        assert len(event.event_id) > 10
        assert event.short_code == "abc123"
        assert event.clicked_at.tzinfo is not None
