"""Build the FastAPI application."""

from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi
from fastapi.staticfiles import StaticFiles

from aitos import __version__
from aitos.api.errors import ErrorHandlers
from aitos.api.routers.analyze import AnalyzeRouter
from aitos.api.routers.cv import CVRouter
from aitos.api.routers.docs import DocsRouter
from aitos.api.routers.health import HealthRouter
from aitos.api.routers.jd import JDRouter
from aitos.api.routers.ollama import OllamaRouter
from aitos.api.routers.report import ReportRouter
from aitos.config import Settings
from aitos.container import ServiceContainer
from aitos.db.database import Database
from aitos.gateways.ollama import OllamaClient, OllamaGateway
from aitos.gateways.tika import TikaClient


class AitosApplication:
    """Construct the app, its container, and the routes registered on it."""

    def __init__(
        self,
        settings: Settings,
        *,
        database: Database | None = None,
        ollama: OllamaClient | None = None,
        tika: TikaClient | None = None,
    ) -> None:
        self.settings = settings
        self.database = database or Database(settings.database_url)
        self.ollama = ollama or OllamaGateway(settings.ollama_url)
        self.tika = tika or TikaClient(settings.tika_url, settings.tika_timeout_ms)

    def build(self) -> FastAPI:
        container = ServiceContainer(self.settings, self.database, self.ollama, self.tika)

        @asynccontextmanager
        async def lifespan(app: FastAPI):
            app.state.container.settings.uploads_path.mkdir(parents=True, exist_ok=True)
            yield
            await app.state.container.shutdown()

        app = FastAPI(
            title="AiToS API",
            version=__version__,
            docs_url=None,
            redoc_url=None,
            openapi_url=None,
            redirect_slashes=False,
            lifespan=lifespan,
        )
        app.state.container = container
        app.state.settings = self.settings
        ErrorHandlers().register(app)
        for router in (
            DocsRouter(self.settings.openapi_file, self.settings.swagger_ui_version),
            HealthRouter(),
            CVRouter(),
            JDRouter(),
            ReportRouter(),
            AnalyzeRouter(),
            OllamaRouter(),
        ):
            router.register(app)
        self.settings.uploads_path.mkdir(parents=True, exist_ok=True)
        app.mount("/uploads", StaticFiles(directory=self.settings.uploads_path), name="uploads")
        app.add_middleware(StripSlashMiddleware)
        _use_declared_error_responses(app)
        return app


class StripSlashMiddleware:
    """Accept ``/api/cv/`` and ``/api/cv`` as the same route without a redirect."""

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] == "http":
            path = scope.get("path", "")
            if len(path) > 1 and path.endswith("/"):
                scope = dict(scope)
                scope["path"] = path.rstrip("/")
        await self.app(scope, receive, send)


def _use_declared_error_responses(app: FastAPI) -> None:
    """Drop FastAPI's automatic 422 so the generated schema matches ``openapi.yaml``."""

    def openapi() -> dict[str, Any]:
        if app.openapi_schema:
            return app.openapi_schema
        schema = get_openapi(title=app.title, version=app.version, routes=app.routes)
        for path_item in schema.get("paths", {}).values():
            for operation in path_item.values():
                if isinstance(operation, dict):
                    operation.get("responses", {}).pop("422", None)
        app.openapi_schema = schema
        return schema

    app.openapi = openapi
