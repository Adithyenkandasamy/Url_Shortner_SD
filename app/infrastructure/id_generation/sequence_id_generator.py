"""Sequence-based ID generator implementation."""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from app.domain.interfaces.id_generator import IDGenerator


class SequenceIDGenerator(IDGenerator):
    """Allocates unique sequential integer IDs using PostgreSQL sequences.

    Falls back to a table-based increment if run against SQLite (e.g. in test suites).
    """

    def __init__(self, session: AsyncSession, sequence_name: str = "urls_id_seq") -> None:
        self._session = session
        self._sequence_name = sequence_name

    async def generate_id(self) -> int:
        """Fetch next integer ID from sequence."""
        bind = self._session.bind
        dialect_name = bind.dialect.name if bind else ""

        if dialect_name == "postgresql":
            try:
                # Use a savepoint so a missing sequence doesn't abort the outer transaction
                async with self._session.begin_nested():
                    query = text(f"SELECT nextval('{self._sequence_name}')")
                    result = await self._session.execute(query)
                    return int(result.scalar_one())
            except Exception:
                # Dynamically create sequence if not yet existing
                await self._session.execute(
                    text(f"CREATE SEQUENCE IF NOT EXISTS {self._sequence_name} START WITH 1")
                )
                query = text(f"SELECT nextval('{self._sequence_name}')")
                result = await self._session.execute(query)
                return int(result.scalar_one())
        else:
            # Fallback for SQLite / test environments without native sequence objects
            query = text("SELECT COALESCE(MAX(id), 0) + 1 FROM urls")
            result = await self._session.execute(query)
            val = result.scalar_one()
            return int(val) if val is not None else 1
