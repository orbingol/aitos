"""Async SQLite engine and session scope.

The application builds one ``Database`` from the configured URL and keeps it
for the process. API requests and the health check open ``session_scope``,
which commits when the block finishes and rolls back when it raises. Each new
connection enables SQLite foreign keys.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy import event
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)


class Database:
    """Owns the async engine and hands out sessions that commit on success.

    Args:
        url: SQLAlchemy URL of the database. The application passes the configured SQLite URL.

    Attributes:
        url: Database URL passed to the constructor.
        engine: Async engine bound to ``url``.
        sessionmaker: Session factory that leaves objects usable after commit.
    """

    def __init__(self, url: str) -> None:
        self.url = url
        self.engine: AsyncEngine = create_async_engine(url)
        self.sessionmaker = async_sessionmaker(self.engine, expire_on_commit=False)
        _enable_sqlite_foreign_keys(self.engine)

    @asynccontextmanager
    async def session_scope(self) -> AsyncIterator[AsyncSession]:
        """Yield a session, commit on success, and roll back on error.

        Yields:
            An open session. The block's success commits. The block's exception rolls
            the session back and is raised again.
        """
        async with self.sessionmaker() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    async def dispose(self) -> None:
        """Close the engine and its pooled connections."""
        await self.engine.dispose()


def _enable_sqlite_foreign_keys(engine: AsyncEngine) -> None:
    @event.listens_for(engine.sync_engine, "connect")
    def _on_connect(connection, _record) -> None:
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()
