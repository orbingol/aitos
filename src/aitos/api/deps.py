"""FastAPI dependencies.

Route parameters use these to reach the service container and to open a
database session. The session closes when the request finishes.
"""

from collections.abc import AsyncIterator

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from aitos.container import ServiceContainer


def get_container(request: Request) -> ServiceContainer:
    """Return the service container stored on the application.

    Args:
        request: Current request.

    Returns:
        The container created when the application started.
    """
    return request.app.state.container


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    """Open a database session for the request and close it afterwards.

    Args:
        request: Current request, used to reach the container.

    Yields:
        A session bound to this request.
    """
    database = get_container(request).database
    async with database.session_scope() as session:
        yield session
