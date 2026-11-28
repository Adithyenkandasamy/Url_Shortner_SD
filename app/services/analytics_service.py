"""Analytics service."""

from typing import Any
from app.domain.exceptions import LinkNotFoundError
from app.domain.interfaces.analytics_repository import AnalyticsRepository
from app.domain.interfaces.url_repository import URLRepository


class AnalyticsService:
    """Service handling analytics reporting."""

    def __init__(
        self,
        analytics_repo: AnalyticsRepository,
        url_repo: URLRepository,
    ) -> None:
        self._analytics_repo = analytics_repo
        self._url_repo = url_repo

    async def get_stats(self, short_code: str) -> dict[str, Any]:
        """Retrieve aggregated statistics for a short code."""
        if not await self._url_repo.exists_by_code(short_code):
            raise LinkNotFoundError(f"Short code '{short_code}' not found")

        return await self._analytics_repo.get_stats(short_code)
