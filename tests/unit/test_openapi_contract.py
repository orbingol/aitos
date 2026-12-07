"""The running app's OpenAPI 3.1 schema stays aligned with contracts/openapi.yaml."""

from pathlib import Path
from typing import Any

import httpx
import pytest
import yaml
from fastapi import FastAPI

pytestmark = pytest.mark.unit

SPEC_PATH = Path(__file__).resolve().parents[2] / "contracts" / "openapi.yaml"
HTTP_METHODS = {"get", "post", "put", "delete", "patch", "options", "head", "trace"}


def _document() -> dict[str, Any]:
    return yaml.safe_load(SPEC_PATH.read_text(encoding="utf-8"))


def _deref(schema: dict[str, Any], components: dict[str, Any]) -> dict[str, Any]:
    if "$ref" not in schema:
        return schema
    name = schema["$ref"].rsplit("/", 1)[-1]
    return components[name]


def _type_name(schema: dict[str, Any]) -> str | None:
    if "type" in schema and not isinstance(schema["type"], list):
        return schema["type"]
    for option in schema.get("anyOf", []):
        if option.get("type") not in {None, "null"}:
            return option["type"]
    return None


def _app(client: httpx.AsyncClient) -> FastAPI:
    return client._transport.app  # type: ignore[attr-defined]


@pytest.mark.asyncio
async def test_paths_methods_and_status_codes_match(client: httpx.AsyncClient) -> None:
    spec = _document()
    generated = _app(client).openapi()
    assert set(spec["paths"]) == set(generated["paths"])
    for path, path_item in spec["paths"].items():
        spec_methods = {method for method in path_item if method in HTTP_METHODS}
        app_methods = {method for method in generated["paths"][path] if method in HTTP_METHODS}
        assert app_methods == spec_methods, path
        for method in spec_methods:
            spec_codes = set(path_item[method]["responses"])
            app_codes = set(generated["paths"][path][method]["responses"])
            assert app_codes == spec_codes, f"{method.upper()} {path}"


@pytest.mark.asyncio
async def test_component_schemas_match(client: httpx.AsyncClient) -> None:
    spec = _document()
    generated = _app(client).openapi()
    spec_schemas = spec["components"]["schemas"]
    app_schemas = generated["components"]["schemas"]
    for name, schema in spec_schemas.items():
        if name == "CVUploadRequest":
            continue
        assert name in app_schemas, name
        spec_properties = schema.get("properties", {})
        app_properties = app_schemas[name].get("properties", {})
        assert set(spec_properties) == set(app_properties), name
        assert set(schema.get("required", [])) == set(app_schemas[name].get("required", [])), name
        for property_name, property_schema in spec_properties.items():
            if "$ref" in property_schema:
                continue
            spec_type = _type_name(property_schema)
            app_type = _type_name(_deref(app_properties[property_name], app_schemas))
            if spec_type and app_type:
                assert spec_type == app_type, f"{name}.{property_name}"


@pytest.mark.asyncio
async def test_upload_schema_accepts_a_binary_file(client: httpx.AsyncClient) -> None:
    generated = _app(client).openapi()
    operation = generated["paths"]["/api/cv"]["post"]
    body = operation["requestBody"]["content"]["multipart/form-data"]["schema"]
    schema = _deref(body, generated["components"]["schemas"])
    assert "file" in schema["properties"]
    assert schema["properties"]["file"].get("format") == "binary"
    assert "file" in schema.get("required", [])
