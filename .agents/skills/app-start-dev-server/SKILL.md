---
name: app-start-dev-server
description: >-
  Starts, stops, and rebuilds the AiToS web stack with scripts/container.sh (Docker Compose or opossum).
  Use when starting the app, stopping it, reading logs, rebuilding after a lockfile change, or starting the production stack.
---

# Dev server

Run from the repository root. Use `scripts/container.sh` only. Leave Node, npm, uv, and Python off the host.

## Start

```bash
scripts/container.sh up --build
```

The script loads `docker-compose.dev.yaml` when `COMPOSE_FILE` is unset.
The frontend waits until the backend healthcheck passes.
The frontend service has its own healthcheck on port 3001.

Set `VITE_USE_POLLING=true` when the runtime does not deliver file events, so Vite reloads on edits.
Compose passes `VITE_USE_POLLING` through.

- Frontend: <http://localhost:3001>
- Backend and Swagger UI: <http://localhost:3000/>
- Ollama: <http://localhost:11434>
- Tika: <http://localhost:9998>

Logs:

```bash
scripts/container.sh logs
```

## Rebuild

After `uv.lock` or `apps/web/package-lock.json` changes:

```bash
scripts/container.sh up --build
```

If the frontend still runs an old install after a lockfile change, run `scripts/container.sh down -v` and start again. That removes the `web_node_modules` volume.

## Production stack

```bash
COMPOSE_FILE=docker-compose.dev.yaml:docker-compose.prod.yaml scripts/container.sh up --build
```

The frontend is at <http://localhost:8080>.
nginx serves the static build and proxies `/api`.
`scripts/container.sh` takes the subcommand first, so set `COMPOSE_FILE` instead of passing `-f`.
Docker Compose and opossum both honor `COMPOSE_FILE`.

## Stop

```bash
scripts/container.sh down
```
