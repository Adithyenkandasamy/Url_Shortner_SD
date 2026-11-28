"""Event Publisher interface."""

from abc import ABC, abstractmethod
from app.domain.entities.click_event import ClickEvent


class EventPublisher(ABC):
    """Abstract interface for publishing domain events."""

    @abstractmethod
    async def publish_click(self, event: ClickEvent) -> None:
        """Publish a ClickEvent to an asynchronous event stream or queue."""
        pass
