"""FastAPI dependencies."""

from collections.abc import AsyncIterator

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from aitos.container import ServiceContainer


def get_container(request: Request) -> ServiceContainer:
    return request.app.state.container


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    database = get_container(request).database
    async with database.session_scope() as session:
        yield session
