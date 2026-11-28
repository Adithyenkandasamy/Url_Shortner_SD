"""Analytics Repository interface."""

from abc import ABC, abstractmethod
from typing import Any
from app.domain.entities.click_event import ClickEvent


class AnalyticsRepository(ABC):
    """Abstract interface for recording and querying click analytics."""

    @abstractmethod
    async def record_click(self, event: ClickEvent) -> None:
        """Persist a click event."""
        pass

    @abstractmethod
    async def get_stats(self, short_code: str) -> dict[str, Any]:
        """Aggregate and retrieve click statistics for a short code."""
        pass
