"""Health route."""

from fastapi import Depends

from aitos.api.deps import get_container
from aitos.api.routers.base import BaseRouter
from aitos.api.schemas.generated import HealthStatus
from aitos.container import ServiceContainer


class HealthRouter(BaseRouter):
    """Report whether the database, Tika, and Ollama are reachable."""

    prefix = ""
    tags = ["health"]

    def configure(self) -> None:
        self.add(
            "/health",
            self.health,
            methods=["GET"],
            response_model=HealthStatus,
            summary="Service health",
            operation_id="getHealth",
        )

    async def health(self, container: ServiceContainer = Depends(get_container)) -> HealthStatus:
        return HealthStatus.model_validate(await container.health.check())
