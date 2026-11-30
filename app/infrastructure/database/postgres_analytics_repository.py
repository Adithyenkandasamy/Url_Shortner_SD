"""PostgreSQL implementation of AnalyticsRepository."""

from typing import Any
from sqlalchemy import func, select, desc
from sqlalchemy.ext.asyncio import AsyncSession
from app.domain.entities.click_event import ClickEvent
from app.domain.interfaces.analytics_repository import AnalyticsRepository
from app.infrastructure.database.models import ClickEventModel


class PostgresAnalyticsRepository(AnalyticsRepository):
    """Analytics repository backed by PostgreSQL."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def record_click(self, event: ClickEvent) -> None:
        """Persist a click event to the database."""
        model = ClickEventModel.from_domain(event)
        self._session.add(model)
        await self._session.flush()

    async def get_stats(self, short_code: str) -> dict[str, Any]:
        """Aggregate and retrieve click statistics for a given short code."""
        # Total clicks
        total_clicks_stmt = select(func.count(ClickEventModel.id)).where(
            ClickEventModel.short_code == short_code
        )
        total_clicks = (await self._session.execute(total_clicks_stmt)).scalar() or 0

        # First and last click timestamps
        time_bounds_stmt = select(
            func.min(ClickEventModel.clicked_at),
            func.max(ClickEventModel.clicked_at)
        ).where(ClickEventModel.short_code == short_code)
        first_click, last_click = (await self._session.execute(time_bounds_stmt)).one()

        # Breakdowns by dimension
        top_referrers = await self._get_top_breakdown(
            short_code=short_code,
            column=ClickEventModel.referer,
            fallback="Direct / None",
            key="referrer",
            limit=10,
        )
        top_devices = await self._get_top_breakdown(
            short_code=short_code,
            column=ClickEventModel.device_category,
            fallback="Unknown",
            key="device",
            limit=5,
        )
        top_browsers = await self._get_top_breakdown(
            short_code=short_code,
            column=ClickEventModel.browser_category,
            fallback="Unknown",
            key="browser",
            limit=5,
        )
        top_os = await self._get_top_breakdown(
            short_code=short_code,
            column=ClickEventModel.os_category,
            fallback="Unknown",
            key="os",
            limit=5,
        )

        return {
            "short_code": short_code,
            "total_clicks": total_clicks,
            "first_click": first_click.isoformat() if first_click else None,
            "last_click": last_click.isoformat() if last_click else None,
            "referrers": top_referrers,
            "devices": top_devices,
            "browsers": top_browsers,
            "operating_systems": top_os,
        }

    async def _get_top_breakdown(
        self,
        short_code: str,
        column: Any,
        fallback: str,
        key: str,
        limit: int,
    ) -> list[dict[str, Any]]:
        """Aggregate click counts grouped by a nullable dimension column.

        Reuses the same COALESCE expression in SELECT and GROUP BY so PostgreSQL
        (asyncpg) binds the fallback literal once rather than as two distinct
        positional parameters.
        """
        dimension_expr = func.coalesce(column, fallback)
        stmt = (
            select(
                dimension_expr.label(key),
                func.count(ClickEventModel.id).label("count"),
            )
            .where(ClickEventModel.short_code == short_code)
            .group_by(dimension_expr)
            .order_by(desc("count"))
            .limit(limit)
        )
        rows = (await self._session.execute(stmt)).all()
        return [{key: getattr(row, key), "count": row.count} for row in rows]
