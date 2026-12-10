---
name: app-run-tests
description: >-
  Runs the AiToS test stack, backend pytest, frontend Vitest, and Playwright.
  Use when running tests, coverage, the mock Ollama stack, a single pytest marker, or the Python 3.12 to 3.15 matrix.
  CLI unit tests run with the backend unit tests. The wheel content check and smoke test are app-build-cli-wheel.
---

# Tests

Run from the repository root. Leave pytest, Node, npm, and uv off the host.

## Full stack

`scripts/run-tests.sh` layers `docker-compose.test.yml` on the dev set.
The test file replaces Ollama with the Python mock and adds `mock-openai` from `tests/mock_openai`.
The backend's `OPENAI_COMPAT_URL` is `http://mock-openai:8000`.
Before `up`, the script writes a random dummy key to `.secrets/ci_openai_compat_api_key` (mode 600).
`docker-compose.test.yml` mounts that file at `/run/secrets/openai_compat_api_key`.
After the health checks it confirms the key is absent from `/health`, `/api/providers`, the backend logs, and the container environment, then deletes the key file on the way out.
`docker-compose.config.yml` keeps a real key commented.
The mock serves `GET /v1/models` and `POST /v1/chat/completions` with the same canned report as `tests/mock_ollama`.
When `OPENAI_COMPAT_URL` is set, one integration test analyzes with provider
`openai-compatible` and model `mock-compat`. On the dev stack that variable is empty, so the test
skips.
`mock_ollama` also lists `gemma3:cloud`.
It runs as compose project `aitos-test` in the main checkout, and `aitos-test-<name>` when `.env.worktree` sets `AITOS_WORKTREE`.
`down -v` leaves the dev volumes alone. The first run takes longer.
`docker-compose.test.yml` clears published ports on the backend, frontend, docs, Tika, and Ollama, so a dev stack can keep 3000, 3001, and 11434.
The script waits with `scripts/container.sh exec` (backend `http://127.0.0.1:3000/health`, Ollama `http://127.0.0.1:11434/api/tags`, frontend `http://127.0.0.1:3001`).
It does not curl those ports on the host.

`AITOS_SUITES` is a comma-separated list with no spaces. Default:
`backend,cli,frontend,integration,e2e,system`. CI often passes one suite
(`cli`, `integration`, `e2e`, or `system`). `PLAYWRIGHT_SHARD` looks like `1/3`.
Set `AITOS_SKIP_PRODUCTION_SMOKE=1` to skip the isolated production smoke
project while still running CLI/API/DB parity.

Suites:

- `backend` — gated unit marker with `--cov=aitos`
- `cli` — CLI subprocess tests in the backend container (when present)
- `frontend` — `npm run test:coverage`
- `integration` — `pytest -m integration` against the mocks
- `e2e` — Playwright (`e2e` profile)
- `system` — CLI/API/DB parity (`tests/system/`), then production smoke on
  `aitos-smoke` / `aitos-smoke-<worktree>` with production compose + test mocks

Traces and screenshots from a failed run are in `artifacts/e2e`.

```bash
scripts/run-tests.sh
AITOS_SUITES=backend,frontend scripts/run-tests.sh
```

## Markers and poe tasks

Strict markers in `pyproject.toml`: `unit`, `integration`, `contract`,
`cli_subprocess`, `system`, `live`.

| Task | What it runs |
| --- | --- |
| `test` | `pytest -m "not integration"` |
| `test-cov` | Gated unit suite + coverage + `scripts/check_coverage_floors.py` |
| `test-coverage` | Older `not integration` coverage run (prefer `test-cov`) |
| `test-integration` | `pytest -m integration` |
| `test-contract` | Schemathesis (`SCHEMATHESIS_PROFILE`, default `pr`) |
| `test-cli` | CLI unit tests and subprocess tests when present |
| `test-system` | `pytest -m system` (exits 0 when none collected) |
| `test-live` | `pytest --live -m live` against a real Ollama |
| `test-stack` | `scripts/run-tests.sh` |

The gated unit marker (aligned across `test-cov`, `scripts/run-tests.sh`
`UNIT_MARKER`, and the `backend-unit` CI job) is:

`not integration and not contract and not cli_subprocess and not system and not live`

System tests live under `tests/system/`. Parity starts `aitos serve` against a
temp home, analyzes through the API and CLI, and checks the shared DB.
Production smoke is an isolated Compose project (mocks, no host ports). Use
`AITOS_SUITES=system scripts/run-tests.sh` or `poe test-system`.

## Backend only

Unit tests use an in-process app, a temporary SQLite database, a fake Ollama gateway, and respx. They do not need the stack:

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh run --rm --no-deps -e AITOS_SKIP_TIKA_WAIT=1 \
  backend uv run pytest -n auto \
  -m "not integration and not contract and not cli_subprocess and not system and not live"
```

`tests/unit/test_import_boundaries.py` runs with those unit tests.
It imports the service and gateway modules and asserts that FastAPI, SQLAlchemy, Alembic, and Starlette are not loaded.
CLI unit tests in `tests/unit/cli/` run with that command. They write resume and job text from `tests/_fixtures/texts.py` because `*.txt` is gitignored.
Do not install the wheel on the host. The wheel content check and smoke test are `app-build-cli-wheel`.

Gated coverage (overall `fail_under` plus package floors):

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh run --rm --no-deps -e AITOS_SKIP_TIKA_WAIT=1 \
  backend uv run pytest -n auto \
  -m "not integration and not contract and not cli_subprocess and not system and not live" \
  --cov=aitos --cov-report=term-missing \
  --cov-report=json:/tmp/aitos-unit-coverage.json
# On the host (or inside the container if the script is mounted):
python scripts/check_coverage_floors.py /tmp/aitos-unit-coverage.json
```

From source: `uv run poe test-cov`.

Integration tests call the Tika and Ollama URLs from the environment. Run them inside the stack from `scripts/run-tests.sh`, or against an already running stack:

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh exec backend uv run pytest -m integration
```

## Coverage gates

Backend (branch coverage, gated unit suite only):

- Overall `fail_under = 87` in `[tool.coverage.report]` (kept above the Phase 2 plan's 85 minimum; package floors are separate)
- Package floors in `[tool.aitos.coverage.package_floors]`, enforced by `scripts/check_coverage_floors.py`:
  - `aitos.services`, `aitos.gateways`, `aitos.cli` → 90%
  - `aitos.api` → 85%
- `generated.py` stays omitted from the coverage run
- CI: `backend-unit` writes JSON and runs the floor script; `coverage-report` re-checks overall `fail_under` and the floors

Frontend (Vitest):

- 85% lines and 80% branches on `apps/web/src/lib` and `apps/web/src/routes`
- Excludes `apps/web/src/lib/components/ui` and `apps/web/src/lib/api/schema.d.ts`

## Python matrix

GitHub Actions job `build` in `.github/workflows/build-package.yml` builds one wheel.
The `test` job installs that wheel and runs the same unit tests on Python 3.12, 3.13, 3.14, and 3.15.
It uses `uv run --no-sync pytest -m "not integration"` with `AITOS_SKIP_TIKA_WAIT=1`.

On this machine, for each `v` in 3.12, 3.13, 3.14, and 3.15:

```bash
container run --rm -v "$PWD:/src" -w /src \
  -e UV_PROJECT_ENVIRONMENT=/tmp/venv \
  -e SETUPTOOLS_SCM_PRETEND_VERSION=0.0.0 \
  -e AITOS_SKIP_TIKA_WAIT=1 \
  ghcr.io/astral-sh/uv:python$v-bookworm-slim \
  uv run --frozen --extra server --python $v \
  pytest -m "not integration" -p no:cacheprovider
```

If that image tag is missing, use `python:$v-slim` and install uv inside the container. The four versions can run in parallel.

## Frontend only

`--no-deps` avoids starting the backend chain.
The frontend image has to be built first.
Vitest uses jsdom.

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh run --rm --no-deps frontend npm run test
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh run --rm --no-deps frontend npm run test:coverage
```

`test:coverage` requires 85% lines and 80% branches on `apps/web/src/lib` and `apps/web/src/routes`.
It excludes `apps/web/src/lib/components/ui` and `apps/web/src/lib/api/schema.d.ts`.
The HTML report is written to `coverage/` in the frontend container.
`scripts/run-tests.sh` copies that directory to `artifacts/frontend`.

## End-to-end

`scripts/run-tests.sh` runs Playwright with the rest of the stack.
Against an already running stack:

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml:docker-compose.test.yml COMPOSE_PROFILES=e2e scripts/container.sh run --rm e2e
```

The `e2e` service uses `mcr.microsoft.com/playwright:v1.65.2-noble`, the same version as `@playwright/test`.
Traces and screenshots are written to `artifacts/e2e`.
