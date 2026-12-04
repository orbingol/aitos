---
name: app-start-dev-server
description: >-
  Starts, stops, and rebuilds the AiToS web stack with scripts/container.sh (Docker Compose or opossum).
  Use when starting the app, stopping it, reading logs, or rebuilding after a lockfile change.
---

# Dev server

Run from the repository root. Use `scripts/container.sh` only. Leave Node, Yarn, uv, and Python off the host.

## Start

```bash
scripts/container.sh up --build
```

The frontend waits until the backend healthcheck passes.

- Frontend: <http://localhost:3001>
- Backend and Swagger UI: <http://localhost:3000/>
- Ollama: <http://localhost:11434>
- Tika: <http://localhost:9998>

Logs:

```bash
scripts/container.sh logs
```

## One-time volume cleanup

The old Node backend left named volumes that this Compose file no longer uses:
`backend_node_modules`, `backend_db`, and `backend_uploads`.
The `frontend_node_modules` volume hides the modules installed by the frontend image.
After the Python switch, or whenever that volume is stale, remove them once:

```bash
scripts/container.sh down -v
```

The next `up --build` creates fresh `backend_venv`, `backend_data`, and `frontend_node_modules` volumes.

## Rebuild

After `backend/uv.lock` or `frontend/yarn.lock` changes:

```bash
scripts/container.sh up --build
```

If the frontend still runs the previous install, run `scripts/container.sh down -v` and start again.

## Stop

```bash
scripts/container.sh down
```
