---
name: app-run-tests
description: >-
  Runs the AiToS test stack, backend pytest, frontend Vitest, and Playwright.
  Use when running tests, coverage, the mock Ollama stack, or a single pytest marker.
---

# Tests

Run from the repository root. Leave pytest, Node, and npm off the host.

## Full stack

`scripts/run-tests.sh` layers `docker-compose.test.yml` on the dev set. The test file replaces Ollama with the Python mock.
It runs as compose project `aitos-test`, so `down -v` leaves the dev volumes alone. The first run takes longer.
It waits for the backend, Ollama, and the frontend healthcheck, runs `uv run pytest --cov=aitos` in the backend,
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

Integration tests call the Tika and Ollama URLs from the environment. Run them inside the stack from `scripts/run-tests.sh`, or against an already running stack:

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh exec backend uv run pytest -m integration
```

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
