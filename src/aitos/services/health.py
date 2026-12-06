"""Reachability checks for the database, Tika, and Ollama."""

from sqlalchemy import func, select

from aitos.db.database import Database
from aitos.db.models import Resume
from aitos.gateways.ollama import OllamaClient
from aitos.gateways.tika import TikaClient


class HealthService:
    """Collect a boolean for each dependency. A failure stays local to that check."""

    def __init__(self, database: Database, tika: TikaClient, ollama: OllamaClient) -> None:
        self._database = database
        self._tika = tika
        self._ollama = ollama

    async def check(self) -> dict[str, bool]:
        return {
            "database": await self._database_ok(),
            "tika": await self._tika.healthy(),
            "ollama": await self._ollama.healthy(),
        }

    async def _database_ok(self) -> bool:
        try:
            async with self._database.session_scope() as session:
                await session.execute(select(func.count()).select_from(Resume))
        except Exception:
            return False
        return True
