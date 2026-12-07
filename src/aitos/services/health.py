"""Reachability checks for the database, Tika, and configured providers.

The health route calls ``HealthService.check`` and returns those results.
Each dependency is probed on its own. A failed probe is false. A failed
optional provider does not change the database, Tika, or Ollama results.
"""

from sqlalchemy import func, select

from aitos.db.database import Database
from aitos.db.models import Resume
from aitos.gateways.llm import LLMProvider
from aitos.gateways.tika import TikaClient
from aitos.services.providers import ProviderRegistry


class HealthService:
    """Collect reachability for the database, Tika, and each provider.

    A failure stays local to that check. ``ollama`` is the ollama provider's
    probe, repeated inside ``providers``.

    Args:
        database: Application database. The check counts rows in the resume
            table.
        tika: Client whose health probe is reported as ``tika``.
        providers: Configured model providers. Each id is probed on its own.
    """

    def __init__(self, database: Database, tika: TikaClient, providers: ProviderRegistry) -> None:
        self._database = database
        self._tika = tika
        self._providers = providers

    async def check(self) -> dict[str, bool | dict[str, bool]]:
        """Return reachability for the database, Tika, Ollama, and each provider.

        Returns:
            ``database``, ``tika``, and ``ollama`` are booleans. ``ollama`` is
            the ollama provider. ``providers`` maps each configured provider id
            to its own probe. A failed optional provider is false and leaves
            the other three booleans unchanged.
        """
        database = await self._database_ok()
        tika = await self._tika.healthy()
        flags: dict[str, bool] = {}
        for provider in self._providers.all():
            flags[provider.info.id] = await self._reachable(provider)
        return {
            "database": database,
            "tika": tika,
            "ollama": flags["ollama"],
            "providers": flags,
        }

    async def _database_ok(self) -> bool:
        try:
            async with self._database.session_scope() as session:
                await session.execute(select(func.count()).select_from(Resume))
        except Exception:
            return False
        return True

    async def _reachable(self, provider: LLMProvider) -> bool:
        try:
            return bool(await provider.healthy())
        except Exception:
            return False
