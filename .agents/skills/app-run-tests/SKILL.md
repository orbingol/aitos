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
It then runs `uv run pytest --cov=aitos` in the backend,
then `npm run test:coverage` in the frontend, then the Playwright `e2e` service, and tears the stack down.
Traces and screenshots from a failed run are in `artifacts/e2e`.

```bash
scripts/run-tests.sh
```

## Backend only

Unit tests use an in-process app, a temporary SQLite database, a fake Ollama gateway, and respx. They do not need the stack:

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh run --rm --no-deps -e AITOS_SKIP_TIKA_WAIT=1 backend uv run pytest -m "not integration"
```

`tests/unit/test_import_boundaries.py` runs with those unit tests.
It imports the service and gateway modules and asserts that FastAPI, SQLAlchemy, Alembic, and Starlette are not loaded.
CLI unit tests in `tests/unit/cli/` run with that command. They write resume and job text from `tests/_fixtures/texts.py` because `*.txt` is gitignored.
Do not install the wheel on the host. The wheel content check and smoke test are `app-build-cli-wheel`.

Integration tests call the Tika and Ollama URLs from the environment. Run them inside the stack from `scripts/run-tests.sh`, or against an already running stack:

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh exec backend uv run pytest -m integration
```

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

`test:coverage` requires 80% lines and 70% branches on `apps/web/src/lib` and `apps/web/src/routes`.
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
