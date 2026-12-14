"""Build the FastAPI application.

``AitosApplication`` opens the database and the Tika and Ollama clients,
builds the service container, and registers the routers. Uploaded files are
mounted at ``/uploads``. A trailing slash is removed before routing, so a
path and that path without the slash hit the same route. Swagger UI reads the
checked-in OpenAPI document. FastAPI's generated schema URL stays disabled.
"""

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
from aitos.api.routers.providers import ProvidersRouter
from aitos.api.routers.report import ReportRouter
from aitos.config import Settings
from aitos.container import ServiceContainer
from aitos.db.database import Database
from aitos.gateways.ollama import OllamaClient, OllamaGateway
from aitos.gateways.tika import TikaClient


class AitosApplication:
    """Construct the app, its container, and the routes registered on it.

    Args:
        settings: Process configuration.
        database: Database to use. When omitted, one is opened from
            ``settings.database_url``.
        ollama: Ollama client. When omitted, an ``OllamaGateway`` is opened
            at ``settings.ollama_url`` with ``settings.llm_timeout_s``.
        tika: Tika client. When omitted, a ``TikaClient`` is opened at
            ``settings.tika_url`` with ``settings.tika_timeout_ms``.
    """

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
        self.ollama = ollama or OllamaGateway(
            settings.ollama_url,
            timeout=settings.llm_timeout_s,
            num_ctx=settings.ollama_num_ctx,
        )
        self.tika = tika or TikaClient(settings.tika_url, settings.tika_timeout_ms)

    def build(self) -> FastAPI:
        """Build the FastAPI application for this process.

        Registers the routers, mounts ``/uploads``, and installs middleware
        that strips a trailing slash. The generated schema drops FastAPI's
        automatic 422 responses. The schema URL itself stays disabled.

        Returns:
            The application uvicorn should serve.
        """
        container = ServiceContainer(self.settings, self.database, self.ollama, self.tika)

        @asynccontextmanager
        async def lifespan(app: FastAPI):
            """Create the upload directory, then close clients on shutdown.

            Args:
                app: Application being started. The container is already on
                    ``app.state``.

            Yields:
                Control to the server while it is running.
            """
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
            ProvidersRouter(),
        ):
            router.register(app)
        self.settings.uploads_path.mkdir(parents=True, exist_ok=True)
        app.mount("/uploads", StaticFiles(directory=self.settings.uploads_path), name="uploads")
        app.add_middleware(StripSlashMiddleware)
        _use_declared_error_responses(app)
        return app


class StripSlashMiddleware:
    """Accept ``/api/cv/`` and ``/api/cv`` as the same route without a redirect.

    Args:
        app: The next ASGI application.
    """

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        """Forward the request after removing a trailing slash.

        An HTTP path longer than ``/`` that ends in ``/`` is rewritten on a
        copy of the scope. Any other scope is forwarded unchanged.

        Args:
            scope: ASGI connection scope.
            receive: ASGI receive callable.
            send: ASGI send callable.
        """
        if scope["type"] == "http":
            path = scope.get("path", "")
            if len(path) > 1 and path.endswith("/"):
                scope = dict(scope)
                scope["path"] = path.rstrip("/")
        await self.app(scope, receive, send)


def _use_declared_error_responses(app: FastAPI) -> None:
    """Drop FastAPI's automatic 422 so the generated schema matches ``openapi.yaml``.

    Args:
        app: Application whose OpenAPI callable is replaced.
    """

    def openapi() -> dict[str, Any]:
        """Return the schema with FastAPI's automatic 422 responses removed.

        Returns:
            The schema. The first result is cached on the application.
        """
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
