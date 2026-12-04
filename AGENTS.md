# Agent instructions

## Context

AiToS analyzes resumes against job descriptions with local Ollama models.
The web app is a Python FastAPI backend and a React frontend.
Shell tools live under `cli/`. Edit the source here and run it through containers.

## Guardrails

- Do not assume. Ask when a choice is open. If these instructions conflict with the user prompt, say so and offer options.
- Do not commit unless the user asks. Do not open a pull request on `origin` unless the user asks.
  When asked, open a draft and leave the merge to the user. Never merge a pull request.
- Always use a branch. Do not push to the default branch.
  If the checkout is the default branch, ask whether the agent should create the branch or the user will.
  Verify that the branch exists.
- Do not install software on the host. Use a container. The host tools are Docker Compose or Apple `container` with [opossum](https://suruseas.github.io/opossum/).
- When something fails, report it and suggest how to fix it.
- Keep the final report brief, and include the important details.

## Stack

- Backend: Python 3.14, FastAPI, Pydantic, SQLAlchemy 2, Alembic, uv. The published contract is `backend/openapi.yaml` (OpenAPI 3.2.0). Generated models are `backend/src/aitos/api/schemas/generated.py`.
- Frontend: React, Vite, Yarn 4.9.4 (`packageManager` in `frontend/package.json`). JSON stays camelCase.
- Images: `python:3.14-slim` for the API, `node:24` for the frontend and the lint image.

## Execution

Run dev, test, lint, and database commands with [`scripts/container.sh`](scripts/container.sh).
Leave Node, Yarn, uv, Python, and pre-commit uninstalled on the host.

`AITOS_COMPOSE_RUNTIME=docker` or `AITOS_COMPOSE_RUNTIME=opossum` selects the runtime. When unset, the script uses `docker compose` if it runs, otherwise opossum.

The `lint` service is behind the `tools` profile. Enable it with `COMPOSE_PROFILES=tools`.

## Preview

- Frontend: <http://localhost:3001>
- Backend and Swagger UI: <http://localhost:3000/>
- Ollama: <http://localhost:11434>
- Tika: <http://localhost:9998>

Swagger UI is served from `backend/openapi.yaml`.
It uses the 3.2 features Swagger UI renders (`info.summary`, tag `summary` and `description`).
Do not add `QUERY`, `in: querystring`, `itemSchema`, `$self`, or tag `parent` / `kind`.

## Surfaces

- `backend/src/aitos/api/` — routers, errors, generated schemas
- `backend/src/aitos/services/` — extraction, prompts, analysis, health
- `backend/src/aitos/gateways/` — Ollama and Tika
- `backend/src/aitos/db/` — models, database, repositories
- `backend/src/aitos/utilities/` — plain functions
- `prompts/` — YAML prompt templates shared by the backend and the CLI. `backend/prompts` and `cli/prompts` are symlinks to it
- `backend/migrations/` — Alembic
- `frontend/src/` — React UI and `services/api.js`
- `cli/` — analyzer and builder scripts
- `docker-compose.yml` — web stack
- `docker-compose.cli.yml` — Tika and Ollama for the CLI

## Verification

- Backend unit tests: `scripts/container.sh run --rm backend uv run pytest -m "not integration"`
- Full stack: `./run-tests.sh`
- Lint: `COMPOSE_PROFILES=tools scripts/container.sh run --rm lint` (a second run should be clean)
- Workflows: `actionlint` in a container, as described in `app-run-linter`
- UI: <http://localhost:3001> can upload a CV, create a job description, analyze, and open a report. Swagger is at <http://localhost:3000/>

GitHub Actions: [`.github/workflows/tests-app.yml`](.github/workflows/tests-app.yml) and [`.github/workflows/pre-commit.yml`](.github/workflows/pre-commit.yml).

## Skills

- `app-start-dev-server` — start, logs, stop, and the one-time volume cleanup
- `app-run-tests` — `run-tests.sh`, pytest markers, frontend Vitest
- `app-run-linter` — pre-commit, ruff, ESLint, actionlint
- `app-manage-database` — Alembic upgrade, a new revision, resetting the data volume
- `app-regenerate-api-models` — edit the OpenAPI 3.2 contract and regenerate Pydantic models
- `app-start-cli-services` — Tika and Ollama for the shell tools
- `app-bump-versions` — uv lock and Yarn, and the ruff-pre-commit rev
- `tool-bump-versions` — action SHAs, pre-commit revisions, image tags
- `tool-commit-changes` — split work into ordered commits on a branch
- `tool-create-pull-request` — open a draft pull request after pre-commit passes, push follow-up commits when one exists, and leave the merge to the user
- `tool-dependency-check` — host git, GitHub CLI, and a container runtime
