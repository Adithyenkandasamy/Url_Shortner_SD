"""ShortURL domain entity."""

from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass
class ShortURL:
    """Represents a shortened URL entity in the domain layer."""

    id: int
    short_code: str
    long_url: str
    created_at: datetime
    updated_at: datetime
    expires_at: datetime | None = None
    is_active: bool = True

    def is_expired(self, current_time: datetime | None = None) -> bool:
        """Check if the URL has expired.

        Args:
            current_time: Optional datetime to test against (defaults to UTC now).

        Returns:
            True if expires_at is set and in the past, False otherwise.
        """
        if self.expires_at is None:
            return False

        now = current_time or datetime.now(timezone.utc)
        # Ensure now and expires_at have compatible timezone awareness
        if self.expires_at.tzinfo is None and now.tzinfo is not None:
            now = now.replace(tzinfo=None)
        elif self.expires_at.tzinfo is not None and now.tzinfo is None:
            now = now.replace(tzinfo=timezone.utc)

        return now >= self.expires_at

    def can_redirect(self, current_time: datetime | None = None) -> bool:
        """Check whether the URL is valid for redirection.

        Returns:
            True if the URL is active and not expired.
        """
        return self.is_active and not self.is_expired(current_time)
