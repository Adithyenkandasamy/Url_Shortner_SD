"""PostgreSQL implementation of URLRepository."""

from datetime import datetime, timezone
from sqlalchemy import select, delete
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from app.domain.entities.short_url import ShortURL
from app.domain.exceptions import AliasAlreadyExistsError, LinkNotFoundError
from app.domain.interfaces.url_repository import URLRepository
from app.infrastructure.database.models import URLModel


class PostgresURLRepository(URLRepository):
    """URL repository backed by PostgreSQL using AsyncSession."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, url: ShortURL) -> ShortURL:
        """Persist a new ShortURL entity."""
        model = URLModel.from_domain(url)
        try:
            async with self._session.begin_nested():
                self._session.add(model)
                await self._session.flush()
            return model.to_domain()
        except IntegrityError as exc:
            raise AliasAlreadyExistsError(
                f"Short code or alias '{url.short_code}' is already taken"
            ) from exc

    async def get_by_code(self, short_code: str) -> ShortURL | None:
        """Retrieve ShortURL by short code."""
        query = select(URLModel).where(URLModel.short_code == short_code)
        result = await self._session.execute(query)
        model = result.scalar_one_or_none()
        return model.to_domain() if model else None

    async def update(self, url: ShortURL) -> ShortURL:
        """Update an existing ShortURL."""
        query = select(URLModel).where(URLModel.short_code == url.short_code)
        result = await self._session.execute(query)
        model = result.scalar_one_or_none()

        if model is None:
            raise LinkNotFoundError(f"Short code '{url.short_code}' not found")

        model.long_url = url.long_url
        model.expires_at = url.expires_at
        model.is_active = url.is_active
        model.updated_at = datetime.now(timezone.utc)

        await self._session.flush()
        await self._session.refresh(model)
        return model.to_domain()

    async def delete(self, short_code: str) -> bool:
        """Delete ShortURL by short code."""
        stmt = delete(URLModel).where(URLModel.short_code == short_code)
        result = await self._session.execute(stmt)
        await self._session.flush()
        return result.rowcount > 0

    async def exists_by_code(self, short_code: str) -> bool:
        """Check if short code exists."""
        query = select(URLModel.id).where(URLModel.short_code == short_code)
        result = await self._session.execute(query)
        return result.scalar_one_or_none() is not None
