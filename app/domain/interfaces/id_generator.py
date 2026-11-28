"""ID Generator interface."""

from abc import ABC, abstractmethod


class IDGenerator(ABC):
    """Abstract interface for unique integer identifier allocation."""

    @abstractmethod
    async def generate_id(self) -> int:
        """Generate a globally unique positive integer identifier."""
        pass
