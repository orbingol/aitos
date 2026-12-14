---
name: app-start-dev-server
description: >-
  Starts, stops, and rebuilds the AiToS web stack with scripts/container.sh (Docker Compose or opossum).
  Use when starting the app, stopping it, reading logs, rebuilding after a lockfile change, or starting the production stack.
  The dev set includes the docs service on port 3002. Production serves the guide at /docs/.
  The backend image installs the server extra and runs aitos serve. Prompt edits under src/aitos/prompts/ reload through the src/ mount.
  The cli service (profile tools) runs the CLI. See app-start-cli-services.
---

# Dev server

Run from the repository root. Use `scripts/container.sh` only. Leave Node, npm, uv, and Python off the host.

## Start

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh up --build
```

Without `COMPOSE_FILE`, both runtimes use `docker-compose.yml` (production).
Dev is `COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml`.
That set publishes the backend on 3000, the Vite frontend on 3001, the docs service on 3002, Tika on 9998, and Ollama on 11434.
Commands that start the dev stack, including `docs`, keep that prefix.
Production is `COMPOSE_FILE=docker-compose.yml` and publishes only port 8080.
`scripts/run-tests.sh` layers `docker-compose.test.yml` on the dev set as project `aitos-test`.
`cli` and `ollama-init` may omit `COMPOSE_FILE` when they use the production image.
`COMPOSE_PROFILES=tools` appends `docker-compose.tools.yml`, which holds `lint`.
The `cli` service is behind the `tools` profile. A normal `up` does not start it. See `app-start-cli-services`.
The frontend waits until the backend healthcheck passes.
The frontend service has its own healthcheck on port 3001.
The backend image installs the `[server]` extra (`--extra server`).
Development runs `uv run aitos serve --host 0.0.0.0 --port 3000 --reload`.
The runtime image runs `uv run --no-default-groups aitos serve --host 0.0.0.0 --port 3000`.
Prompt edits under `src/aitos/prompts/` reload through the `src/` mount, so they do not need an image rebuild.
The dev `docs` service (`aitos-docs:dev`) reloads the Sphinx guide. See `app-build-docs`.

`docker-compose.yml` includes `docker-compose.config.yml`.
That file sets `OPENAI_COMPAT_*` and `LLM_TIMEOUT_S` on the backend.
The URL is empty unless you edit it, so the OpenAI-compatible provider stays off.
The API key is a commented Compose secret. Uncomment it only when the key file exists.
See `docs/aitos/guide/providers.rst`.

Ollama Cloud uses the local daemon. With the stack running:

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh exec ollama ollama signin
```

`uv run poe ollama-signin` is the same command. `down -v` deletes `ollama_data` and signs the container out.

### Host Ollama

Keep Tika in Compose and use Ollama on the host (including MLX):

```bash
AITOS_HOST_OLLAMA=1 AITOS_OLLAMA_MLX=true \
  COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml \
  scripts/container.sh up --build
```

Or `uv run poe up --host-ollama`. That appends `docker-compose.host-ollama.yml` (Compose `ollama` off). Pull models on the host (`ollama pull ...`); do not run `setup-ollama`. On opossum, when `AITOS_OLLAMA_URL` is unset, `scripts/container.sh` sets it from the Compose network gateway.

Set `VITE_USE_POLLING=true` when the runtime does not deliver file events, so Vite reloads on edits.
Compose passes `VITE_USE_POLLING` through.

- Frontend: <http://localhost:3001>
- Backend and Swagger UI: <http://localhost:3000/api/docs> (`/` redirects there)
- Docs: <http://localhost:3002>
- Ollama: <http://localhost:11434>
- Tika: <http://localhost:9998>

In a git worktree, `scripts/container.sh` reads `.env.worktree`.
Slot N publishes `3000 + 100N`, `3001 + 100N`, `3002 + 100N`, `9998 + 100N`, and `11434 + 100N`.
Production uses `8080 + 100N`. Image tags gain `AITOS_IMAGE_SUFFIX`.
Open the ports from `.env.worktree`, not the slot 0 list above. See `tool-manage-worktrees`.

Logs:

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh logs
```

## Rebuild

After `uv.lock` or `apps/web/package-lock.json` changes:

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh up --build
```

If the frontend still runs an old install after a lockfile change, run this and start again.
That removes the `web_node_modules` volume.

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh down -v
```

## Production stack

```bash
COMPOSE_FILE=docker-compose.yml scripts/container.sh up --build
```

Everything is on <http://localhost:8080> (the UI, `/api`, `/api/docs`, and the guide at `/docs/`), or on `AITOS_HTTP_PORT` in a worktree. No other port is published.
Pull models with `COMPOSE_FILE=docker-compose.yml scripts/container.sh exec ollama ollama pull <model>`.
`scripts/container.sh` takes the subcommand first, so set `COMPOSE_FILE` instead of passing `-f`.
Docker Compose and opossum both honor `COMPOSE_FILE`.

## Stop

Stops the dev set.

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh down
```
