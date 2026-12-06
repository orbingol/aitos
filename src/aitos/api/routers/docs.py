"""Serve Swagger UI and the OpenAPI document from ``openapi.yaml`` under ``/api``."""

from pathlib import Path

from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from aitos import __version__
from aitos.api.routers.base import BaseRouter
from aitos.utilities.yaml_io import load_yaml


class DocsRouter(BaseRouter):
    """Swagger UI at ``/api/docs``, backed by the checked-in OpenAPI document.

    The spec is at ``/api/openapi.json`` and ``/api/openapi.yaml``.
    ``GET /`` redirects to ``/api/docs``.
    """

    prefix = ""
    tags = ["docs"]

    def __init__(self, openapi_path: Path, swagger_ui_version: str) -> None:
        self._openapi_path = openapi_path
        self._swagger_ui_version = swagger_ui_version
        super().__init__()

    def configure(self) -> None:
        self.add("/", self.redirect_to_docs, methods=["GET"], include_in_schema=False)
        self.add("/api/docs", self.swagger, methods=["GET"], include_in_schema=False)
        self.add("/api/openapi.yaml", self.yaml_spec, methods=["GET"], include_in_schema=False)
        self.add("/api/openapi.json", self.json_spec, methods=["GET"], include_in_schema=False)

    async def redirect_to_docs(self) -> RedirectResponse:
        return RedirectResponse("/api/docs", status_code=307)

    async def swagger(self) -> HTMLResponse:
        version = self._swagger_ui_version
        page = get_swagger_ui_html(
            openapi_url="/api/openapi.json",
            title="AiToS API Documentation",
            swagger_js_url=f"https://cdn.jsdelivr.net/npm/swagger-ui-dist@{version}/swagger-ui-bundle.js",
            swagger_css_url=f"https://cdn.jsdelivr.net/npm/swagger-ui-dist@{version}/swagger-ui.css",
        )
        style = b"<style>.swagger-ui .topbar { display: none }</style>"
        body = page.body.replace(b"</head>", style + b"</head>")
        return HTMLResponse(body)

    async def yaml_spec(self) -> Response:
        text = self._openapi_path.read_text(encoding="utf-8")
        return Response(text, media_type="application/yaml")

    async def json_spec(self) -> dict:
        document = load_yaml(self._openapi_path)
        document["info"]["version"] = __version__
        return document
