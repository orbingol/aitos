"""Swagger UI and the checked-in OpenAPI document."""

import httpx
import pytest

from aitos import __version__
from tests._helpers.http import DOCS, OPENAPI_JSON, OPENAPI_YAML

pytestmark = pytest.mark.unit


@pytest.mark.asyncio
async def test_swagger_ui_uses_the_checked_in_spec(client: httpx.AsyncClient) -> None:
    page = await client.get(DOCS)
    assert page.status_code == 200
    assert "swagger-ui" in page.text
    assert "swagger-ui-dist@5.32.2" in page.text
    assert OPENAPI_JSON in page.text
    spec = await client.get(OPENAPI_JSON)
    assert spec.status_code == 200
    assert spec.json()["openapi"] == "3.2.0"
    assert spec.json()["info"]["summary"]
    assert spec.json()["info"]["version"] == __version__


@pytest.mark.asyncio
async def test_openapi_yaml_is_the_checked_in_document(client: httpx.AsyncClient) -> None:
    spec = await client.get(OPENAPI_YAML)
    assert spec.status_code == 200
    assert spec.headers["content-type"].startswith("application/yaml")
    assert "openapi: 3.2.0" in spec.text


@pytest.mark.asyncio
async def test_root_redirects_to_api_docs(client: httpx.AsyncClient) -> None:
    response = await client.get("/")
    assert response.status_code == 307
    assert response.headers["location"] == DOCS
