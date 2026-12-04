---
name: app-bump-versions
description: >-
  Bumps backend Python dependencies with uv and frontend Yarn dependencies.
  Use when updating pyproject.toml, uv.lock, frontend/package.json, or yarn.lock.
  Also keeps the ruff-pre-commit rev aligned with the locked ruff version.
---

# Bump application versions

From the repository root. Do not commit unless the user asks. Leave uv and Yarn off the host.

## Backend

```bash
scripts/container.sh run --rm backend uv lock --upgrade
scripts/container.sh run --rm backend uv run pytest -m "not integration"
```

When the locked `ruff` version changes, set the `astral-sh/ruff-pre-commit` `rev` in `.pre-commit-config.yaml` to `v` plus that version (for example `v0.17.6`).

## Frontend

The `lint` image is Node 24 and mounts the repository, so Yarn writes `frontend/package.json` and `frontend/yarn.lock` on the host.
`corepack yarn` uses the `packageManager` field. The service is behind the `tools` profile.

```bash
COMPOSE_PROFILES=tools scripts/container.sh run --rm lint sh -c 'cd /app/frontend && corepack yarn up'
COMPOSE_PROFILES=tools scripts/container.sh run --rm lint sh -c 'cd /app/frontend && corepack yarn install'
```

`yarn up` respects the `resolutions` in `frontend/package.json`. Drop a resolution only when `yarn why` shows the package is no longer in the frontend tree.

Rebuild the frontend image after the lockfile changes, and remove the `frontend_node_modules` volume if it still holds the previous install (`app-start-dev-server`).
