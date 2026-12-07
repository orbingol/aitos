"""Health route.

``GET /health`` asks the health service whether the database, Tika, and Ollama
are reachable, and returns that result.
"""

from fastapi import Depends

from aitos.api.deps import get_container
from aitos.api.routers.base import BaseRouter
from aitos.api.schemas.generated import HealthStatus
from aitos.container import ServiceContainer


class HealthRouter(BaseRouter):
    """Report whether the database, Tika, and Ollama are reachable.

    ``GET /health`` calls the health service and returns that reachability.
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
            summary="Service health",
            operation_id="getHealth",
        )

    async def health(self, container: ServiceContainer = Depends(get_container)) -> HealthStatus:
        """Return whether the database, Tika, and Ollama are reachable.

        Args:
            container: Services used to run the check.

        Returns:
            The reachability payload from the health service.
        """
        return HealthStatus.model_validate(await container.health.check())
