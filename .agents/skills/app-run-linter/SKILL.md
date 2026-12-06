---
name: app-run-linter
description: >-
  Runs pre-commit, ruff, frontend ESLint, svelte-check, and actionlint.
  Use when linting, formatting, or checking GitHub workflows.
---

# Lint and format

From the repository root. Leave uv, pre-commit, Node, and npm off the host.

## Pre-commit

The `lint` service is behind the `tools` profile, so a normal `up` does not start it.

```bash
COMPOSE_PROFILES=tools scripts/container.sh run --rm lint
```

That runs every hook in `.pre-commit-config.yaml`: whitespace, newlines, YAML, TOML, CRLF, tabs,
markdownlint, ruff, and the frontend ESLint hook.
The Compose hook resolves the compose files with `docker:29.10.1-cli`.
The lint image has no Docker CLI, so that hook skips there. GitHub Actions runs it.
Hooks may modify the working tree. Run it a second time to confirm it is clean.

The ruff hook `rev` matches the `ruff` version in `uv.lock`. `app-bump-versions` updates both together.

The frontend ESLint hook covers `.js`, `.ts`, and `.svelte`, and installs dependencies with `npm ci`.

## Backend ruff

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh run --rm backend uv run ruff check src tests migrations
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh run --rm backend uv run ruff format src tests migrations
```

`pyproject.toml` excludes `src/aitos/api/schemas/generated.py`.

## Frontend

`--no-deps` avoids starting the backend chain.
The frontend image has to be built first.

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh run --rm --no-deps frontend npm run lint
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh run --rm --no-deps frontend npm run check
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh run --rm --no-deps frontend npm run format:check
```

`npm run lint` runs ESLint with `--max-warnings 0`.
`npm run check` runs `svelte-kit sync` and `svelte-check`.
`npm run format:check` runs Prettier.

## Workflows

```bash
docker run --rm -v "$PWD:/repo" -w /repo rhysd/actionlint:1.7.12
```

Use a pinned `rhysd/actionlint` tag. opossum cannot run that one-off image; use Docker or Apple `container` for this check.
Workflow files are `.github/workflows/tests-app.yml`, `pre-commit.yml`, `tests-cli.yml`,
`tests-cli-docker.yml`, and `release-cli.yml`.
