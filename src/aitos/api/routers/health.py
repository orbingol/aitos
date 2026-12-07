"""Health route.

``GET /health`` asks the health service whether the database, Tika, Ollama,
and each configured provider are reachable, and returns that result. A failed
optional provider stays inside ``providers`` and does not change the other
flags. The response is 200.
"""

from fastapi import Depends

from aitos.api.deps import get_container
from aitos.api.routers.base import BaseRouter
from aitos.api.schemas.generated import HealthStatus
from aitos.container import ServiceContainer


class HealthRouter(BaseRouter):
    """Report whether the database, Tika, Ollama, and each provider are reachable.

    ``GET /health`` calls the health service and returns that reachability.
    An optional provider that is down is false in ``providers`` and leaves
    ``ollama`` unchanged.
    """

    prefix = ""
    tags = ["health"]

    def configure(self) -> None:
        """Register the health route."""
        self.add(
            "/health",
            self.health,
            methods=["GET"],
            response_model=HealthStatus,
            response_model_exclude_none=True,
            summary="Service health",
            operation_id="getHealth",
        )

    async def health(self, container: ServiceContainer = Depends(get_container)) -> HealthStatus:
        """Return whether the database, Tika, Ollama, and each provider are reachable.

        Args:
            container: Services used to run the check.

        Returns:
            The reachability payload from the health service. ``providers``
            maps each configured provider id to a boolean.
        """
        return HealthStatus.model_validate(await container.health.check())
