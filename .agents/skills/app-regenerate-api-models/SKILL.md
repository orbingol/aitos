---
name: app-regenerate-api-models
description: >-
  Regenerates Pydantic models from backend/openapi.yaml and runs the spec and contract tests.
  Use when editing the API contract, adding a field, or changing a response.
---

# Regenerate API models

From the repository root. Do not edit `backend/src/aitos/api/schemas/generated.py` by hand.

## Edit the contract

`backend/openapi.yaml` is OpenAPI 3.2.0. Stay within what Swagger UI renders:

- `info.summary`
- tags with `summary` and `description`

Do not add `QUERY`, `in: querystring`, `itemSchema`, `$self`, or tag `parent` / `kind`.
FastAPI still emits 3.1.0. The contract test compares paths, methods, status codes, and component schemas,
and it ignores the version field, tags, and descriptions.

JSON field names stay camelCase. The generator writes snake_case Python fields with aliases.

## Generate

```bash
scripts/container.sh run --rm backend uv run datamodel-codegen
```

The flags live in `[tool.datamodel-codegen]` in `backend/pyproject.toml`.

## Check

```bash
scripts/container.sh run --rm backend uv run pytest tests/unit/test_openapi_spec.py tests/unit/test_openapi_contract.py
```

`openapi-spec-validator` validates the file as OpenAPI 3.2. The contract test fails when the FastAPI routes drift from the spec.
