# AiToS Backend

Python 3.14 REST API for resume analysis with local Ollama models.
FastAPI serves the HTTP API. Pydantic models are generated from `openapi.yaml` (OpenAPI 3.2.0).
SQLAlchemy and Alembic own the SQLite database.
Routes and the scoring fields are in [README.dev.md](README.dev.md).

## Layout

- `src/aitos/api/` — class-based routers, error handlers, generated schemas
- `src/aitos/services/` — extraction, prompts, parsing, analysis, health
- `src/aitos/gateways/` — Ollama and Apache Tika clients
- `src/aitos/db/` — models, the database class, repositories
- `src/aitos/utilities/` — shared functions
- `migrations/` — Alembic revisions
- `prompts/` — symlink to the shared templates in `../prompts/`, for a local run. Compose mounts the real directory at `/app/prompts`
- `tests/` — pytest (`unit` and `integration` markers)

## Run

From the repository root, with Docker Compose or opossum:

```bash
scripts/container.sh up --build backend
```

Swagger UI is at <http://localhost:3000/>. The published contract is `openapi.yaml`. FastAPI's own schema is not served.

The container entrypoint waits for Tika, runs `alembic upgrade head`, then starts uvicorn.

## Configuration

The package version comes from the latest git tag (`v1.2.3` becomes `1.2.3`).
With no tag, setuptools-scm uses `1.0.0`.
`scripts/container.sh` and `./run-tests.sh` pass that tag into the image, because the backend build cannot see the repository `.git` directory.

Copy `.env.example` to `.env` when running outside Compose.
That file is a link to the repository root example.
Compose sets `DATABASE_URL`, `UPLOADS_DIR`, `TIKA_URL`, and `OLLAMA_URL` itself.

`OLLAMA_MLX=true` returns the `apple` tag from each entry's `alt` list in `prompts/recommended-models.yaml` in place of `name`.
Set it only when `OLLAMA_URL` points at native Ollama on Apple Silicon.
Compose reads `AITOS_OLLAMA_URL` and `AITOS_OLLAMA_MLX`, so a root `.env` does not replace the in-network Ollama URL:

```bash
AITOS_OLLAMA_URL=http://host.docker.internal:11434 AITOS_OLLAMA_MLX=true scripts/container.sh up
```

`TIKA_ENABLE=false` switches PDF and DOCX uploads to the local pypdf and mammoth extractors.

## Tests

Unit tests do not need Tika or Ollama:

```bash
scripts/container.sh run --rm backend uv run pytest -m "not integration"
```

The full stack, including integration tests, is `./run-tests.sh` from the repository root.

## Regenerate models

After editing `openapi.yaml`:

```bash
scripts/container.sh run --rm backend uv run datamodel-codegen
```

Then run `tests/unit/test_openapi_spec.py` and `tests/unit/test_openapi_contract.py`. Do not edit `src/aitos/api/schemas/generated.py` by hand.
