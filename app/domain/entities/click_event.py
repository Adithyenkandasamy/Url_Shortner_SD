"""ClickEvent domain entity."""

from dataclasses import dataclass
from datetime import datetime, timezone
import uuid


@dataclass
class ClickEvent:
    """Represents an analytical click event triggered by a redirect."""

    short_code: str
    clicked_at: datetime
    event_id: str = ""
    user_agent: str | None = None
    referer: str | None = None
    device_category: str | None = None
    browser_category: str | None = None
    os_category: str | None = None

    def __post_init__(self) -> None:
        if not self.event_id:
            self.event_id = str(uuid.uuid4())
        if self.clicked_at.tzinfo is None:
            self.clicked_at = self.clicked_at.replace(tzinfo=timezone.utc)
