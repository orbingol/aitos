---
name: app-run-tests
description: >-
  Runs the AiToS test stack, backend pytest, and frontend Vitest.
  Use when running tests, coverage, the mock Ollama stack, or a single pytest marker.
---

# Tests

Run from the repository root. Leave pytest, Node, and Yarn off the host.

## Full stack

`./run-tests.sh` starts Compose with `docker-compose.test.yml`, which replaces Ollama with the Python mock.
It waits for `/health` and `/api/tags`, runs `uv run pytest --cov=aitos` in the backend,
then `yarn test:coverage` in the frontend, and tears the stack down.

```bash
./run-tests.sh
```

## Backend only

Unit tests use an in-process app, a temporary SQLite database, a fake Ollama gateway, and respx. They do not need the stack:

```bash
scripts/container.sh run --rm backend uv run pytest -m "not integration"
```

Integration tests call the Tika and Ollama URLs from the environment. Run them inside the stack from `./run-tests.sh`, or against an already running stack:

```bash
scripts/container.sh exec backend uv run pytest -m integration
```

## Frontend only

```bash
scripts/container.sh run --rm frontend yarn test
scripts/container.sh run --rm frontend yarn test:coverage
```

The frontend service has to be built first (`scripts/container.sh up --build frontend` or a previous `up`). Vitest uses jsdom.
