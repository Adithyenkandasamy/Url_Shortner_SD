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

        # Top referrers
        top_referrers_stmt = (
            select(
                func.coalesce(ClickEventModel.referer, "Direct / None").label("referrer"),
                func.count(ClickEventModel.id).label("count")
            )
            .where(ClickEventModel.short_code == short_code)
            .group_by(func.coalesce(ClickEventModel.referer, "Direct / None"))
            .order_by(desc("count"))
            .limit(10)
        )
        top_referrers = [
            {"referrer": row.referrer, "count": row.count}
            for row in (await self._session.execute(top_referrers_stmt)).all()
        ]

        # Top devices
        top_devices_stmt = (
            select(
                func.coalesce(ClickEventModel.device_category, "Unknown").label("device"),
                func.count(ClickEventModel.id).label("count")
            )
            .where(ClickEventModel.short_code == short_code)
            .group_by(func.coalesce(ClickEventModel.device_category, "Unknown"))
            .order_by(desc("count"))
            .limit(5)
        )
        top_devices = [
            {"device": row.device, "count": row.count}
            for row in (await self._session.execute(top_devices_stmt)).all()
        ]

        # Top browsers
        top_browsers_stmt = (
            select(
                func.coalesce(ClickEventModel.browser_category, "Unknown").label("browser"),
                func.count(ClickEventModel.id).label("count")
            )
            .where(ClickEventModel.short_code == short_code)
            .group_by(func.coalesce(ClickEventModel.browser_category, "Unknown"))
            .order_by(desc("count"))
            .limit(5)
        )
        top_browsers = [
            {"browser": row.browser, "count": row.count}
            for row in (await self._session.execute(top_browsers_stmt)).all()
        ]

        # Top operating systems
        top_os_stmt = (
            select(
                func.coalesce(ClickEventModel.os_category, "Unknown").label("os"),
                func.count(ClickEventModel.id).label("count")
            )
            .where(ClickEventModel.short_code == short_code)
            .group_by(func.coalesce(ClickEventModel.os_category, "Unknown"))
            .order_by(desc("count"))
            .limit(5)
        )
        top_os = [
            {"os": row.os, "count": row.count}
            for row in (await self._session.execute(top_os_stmt)).all()
        ]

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
