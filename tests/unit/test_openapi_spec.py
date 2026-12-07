"""The checked-in OpenAPI document is 3.2 and stays within what Swagger UI renders."""

from pathlib import Path

import pytest
import yaml

pytestmark = pytest.mark.unit

SPEC_PATH = Path(__file__).resolve().parents[2] / "contracts" / "openapi.yaml"
FORBIDDEN_KEYS = {"$self", "itemSchema", "additionalOperations"}


def _walk(value, seen: list[str]) -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            if key in FORBIDDEN_KEYS:
                seen.append(key)
            _walk(child, seen)
    elif isinstance(value, list):
        for child in value:
            _walk(child, seen)


def test_spec_does_not_use_unrendered_openapi_32_constructs() -> None:
    document = yaml.safe_load(SPEC_PATH.read_text(encoding="utf-8"))
    assert document["openapi"] == "3.2.0"
    assert document["info"]["summary"]
    for tag in document["tags"]:
        assert tag["summary"]
        assert "parent" not in tag
        assert "kind" not in tag
    found: list[str] = []
    _walk(document, found)
    assert found == []
    for path_item in document["paths"].values():
        assert "query" not in path_item
        for value in path_item.values():
            if not isinstance(value, dict):
                continue
            for parameter in value.get("parameters", []):
                assert parameter.get("in") != "querystring"


def test_spec_validates_as_openapi_32() -> None:
    from openapi_spec_validator import OpenAPIV32SpecValidator, validate

    document = yaml.safe_load(SPEC_PATH.read_text(encoding="utf-8"))
    validate(document, cls=OpenAPIV32SpecValidator)
