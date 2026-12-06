"""Shared repository operations."""

from sqlalchemy.ext.asyncio import AsyncSession

from aitos.db.base import Base


class BaseRepository[ModelT: Base]:
    """Session-bound repository for one table."""

    model: type[ModelT]

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, entity: ModelT) -> ModelT:
        self.session.add(entity)
        await self.session.flush()
        return entity

    async def delete(self, entity: ModelT) -> None:
        await self.session.delete(entity)
        await self.session.flush()
