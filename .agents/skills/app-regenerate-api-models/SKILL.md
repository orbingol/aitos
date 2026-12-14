---
name: app-regenerate-api-models
description: >-
  Regenerates Pydantic models from contracts/openapi.yaml, regenerates the frontend API types, and runs the spec and contract tests.
  Use when editing the API contract, adding a field, or changing a response.
  The datamodel-codegen target is Python 3.12.
---

# Regenerate API models

From the repository root. Do not edit `src/aitos/api/schemas/generated.py` by hand.

## Edit the contract

`contracts/openapi.yaml` is OpenAPI 3.2.0. Stay within what Swagger UI renders:

- `info.summary`
- tags with `summary` and `description`

Do not add `QUERY`, `in: querystring`, `itemSchema`, `$self`, or tag `parent` / `kind`.
Keep `servers` relative (`/`), so Swagger works on both ports.
FastAPI still emits 3.1.0. The contract test compares paths, methods, status codes, and component schemas,
and it ignores the version field, tags, and descriptions.

JSON field names stay camelCase. The generator writes snake_case Python fields with aliases.

Provider schemas are `Provider`, `ProvidersResponse`, `ProviderModel`, and `ProviderModelsResponse`.
`Provider` may include optional `baseUrl` (server origin only; never an API key).
`AnalyzeRequest` and `ReanalyzeRequest` take an optional `provider` (default `ollama`).
`Report` and `ReportListItem` require `provider`.
`OllamaModel` has an optional `remote`. `HealthStatus` has an optional `providers` map.
`POST /api/providers/{id}/pull` and `DELETE /api/providers/{id}/delete` reuse `ModelNameRequest`, `ModelPullResponse`, and `ModelDeleteResponse`, and they document 409.

## Generate

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh run --rm backend uv run datamodel-codegen
```

The flags live in `[tool.datamodel-codegen]` in `pyproject.toml`.
`target-python-version` is `3.12`.

## Frontend types

The frontend container does not mount the repository root.
Run this in the lint image, which mounts the repository:

```bash
COMPOSE_PROFILES=tools scripts/container.sh run --rm lint sh -c 'cd /app/apps/web && npm ci && npm run gen:api'
```

`npm run gen:api` runs `npx --yes openapi-typescript@7.13.0` and writes `apps/web/src/lib/api/schema.d.ts`.
OpenAPI 3.2.0 is accepted directly.

Then run the type check so errors from the contract change show up.
The frontend image has to be built first.
The frontend service bind-mounts `apps/web/src` at `/app/src`, so the new `schema.d.ts` is visible without a rebuild.

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh run --rm --no-deps frontend npm run check
```

Commit `apps/web/src/lib/api/schema.d.ts` with the contract change.

## Check

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh run --rm backend uv run pytest tests/unit/test_openapi_spec.py tests/unit/test_openapi_contract.py
```

`openapi-spec-validator` validates the file as OpenAPI 3.2. The contract test fails when the FastAPI routes drift from the spec.
