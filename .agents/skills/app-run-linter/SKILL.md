---
name: app-run-linter
description: >-
  Runs pre-commit, ruff, frontend ESLint, and actionlint.
  Use when linting, formatting, or checking GitHub workflows.
---

# Lint and format

From the repository root. Leave uv, pre-commit, Node, and Yarn off the host.

## Pre-commit

The `lint` service is behind the `tools` profile, so a normal `up` does not start it.

```bash
COMPOSE_PROFILES=tools scripts/container.sh run --rm lint
```

That runs every hook in `.pre-commit-config.yaml`: whitespace, newlines, YAML, TOML, CRLF, tabs,
markdownlint, ruff, and the frontend ESLint hook.
Hooks may modify the working tree. Run it a second time to confirm it is clean.

The ruff hook `rev` matches the `ruff` version in `backend/uv.lock`. `app-bump-versions` updates both together.

## Backend ruff

```bash
scripts/container.sh run --rm backend uv run ruff check src tests migrations
scripts/container.sh run --rm backend uv run ruff format src tests migrations
```

`backend/pyproject.toml` excludes `src/aitos/api/schemas/generated.py`.

## Frontend ESLint

```bash
scripts/container.sh run --rm frontend yarn lint
```

## Workflows

```bash
docker run --rm -v "$PWD:/repo" -w /repo rhysd/actionlint:1.7.12
```

Use a pinned `rhysd/actionlint` tag. opossum cannot run that one-off image; use Docker or Apple `container` for this check.
Workflow files are `.github/workflows/tests-app.yml`, `pre-commit.yml`, `tests-cli.yml`,
`tests-cli-docker.yml`, and `release-cli.yml`.
