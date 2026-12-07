---
name: app-bump-versions
description: >-
  Bumps backend Python dependencies with uv and frontend npm dependencies.
  Use when updating pyproject.toml, uv.lock, apps/web/package.json, or apps/web/package-lock.json.
  Also keeps the ruff-pre-commit rev aligned with the locked ruff version.
  Base dependencies must stay usable without the API stack. Typer stays in the base dependencies.
  API-only packages go in the [server] extra. poethepoet stays in the dev group.
  Sphinx and Furo stay in the docs group.
---

# Bump application versions

From the repository root. Do not commit unless the user asks. Leave uv and npm off the host.

## Backend

A new base dependency must be safe to import without the API stack.
Typer is a base dependency. The console script is `aitos`. Do not move Typer into the `[server]` extra.
API-only packages go in the `[server]` extra: FastAPI, uvicorn, SQLAlchemy, aiosqlite, Alembic, and python-multipart.
`tests/unit/test_import_boundaries.py` enforces that split.
`uv lock --upgrade` is unchanged.

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh run --rm backend uv lock --upgrade
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh run --rm --no-deps -e AITOS_SKIP_TIKA_WAIT=1 backend uv run pytest -m "not integration"
```

When the locked `ruff` version changes, set the `astral-sh/ruff-pre-commit` `rev` in `.pre-commit-config.yaml` to `v` plus that version (for example `v0.17.6`).

## Docs group and poethepoet

`poethepoet` stays in the `dev` group. It is the `poe` runner (`uv run poe`).
Sphinx, Furo, sphinx-autobuild, sphinx-copybutton, and sphinxcontrib-typer stay in the `docs` group.
`[tool.uv] default-groups` is `["dev", "docs"]`.
The API image syncs with `--no-default-groups --extra server`, so the docs group stays out of the runtime image.
The docs image syncs `--no-default-groups --group docs --extra server`.
Do not move those packages into the base dependencies or the `[server]` extra.

## Frontend

The `lint` image is Node 26 and mounts the repository, so npm writes `apps/web/package.json` and `apps/web/package-lock.json` on the host.
The service is behind the `tools` profile.

```bash
COMPOSE_PROFILES=tools scripts/container.sh run --rm lint sh -c 'cd /app/apps/web && npm outdated'
COMPOSE_PROFILES=tools scripts/container.sh run --rm lint sh -c 'cd /app/apps/web && npm update'
COMPOSE_PROFILES=tools scripts/container.sh run --rm lint sh -c 'cd /app/apps/web && npm install <pkg>@latest'
```

`npm update` moves dependencies inside the ranges in `apps/web/package.json`.
`npm install <pkg>@latest` is for a major bump.
Use an npm `overrides` entry only for a security fix.
Remove it once `npm ls <pkg>` shows it is no longer needed.

TypeScript stays on 6.x until SvelteKit, `svelte-check`, and `typescript-eslint` accept 7.
The pinned `openapi-typescript` version lives in the `gen:api` script (`apps/web/scripts/gen-api.mjs`), not in `devDependencies`.
Bump `@playwright/test` and the Playwright image tag in `docker-compose.test.yml` together.
Do not bump one alone.

Rebuild the frontend image after `apps/web/package-lock.json` changes (`app-start-dev-server`).
