"""Shared repository operations.

The resume, job description, and report repositories subclass
``BaseRepository``. ``add`` and ``delete`` flush on the request session so a
later read in the same request sees the change. The session commits when the
request ends.
"""

from sqlalchemy.ext.asyncio import AsyncSession

from aitos.db.base import Base


class BaseRepository[ModelT: Base]:
    """Session-bound repository for one table.

    Args:
        session: Open session for this request. This repository flushes changes
            here, and ``Database.session_scope`` commits them.

    Attributes:
        model: Mapped class stored by this repository. Subclasses set it.
        session: Session passed to the constructor.
    """

    model: type[ModelT]

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, entity: ModelT) -> ModelT:
        """Insert ``entity`` and flush so its key is available.

        Args:
            entity: New row. The primary key is filled in when it was missing.

        Returns:
            The same instance after the flush.
        """
        self.session.add(entity)
        await self.session.flush()
        return entity

    async def delete(self, entity: ModelT) -> None:
        """Delete ``entity`` and flush.

        Args:
            entity: Row in this session.
        """
        await self.session.delete(entity)
        await self.session.flush()
