# Agent instructions

## Context

AiToS analyzes resumes against job descriptions with local Ollama models.
The web app is a Python FastAPI backend and a SvelteKit frontend.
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
- Frontend: SvelteKit 3 (Svelte 5), TypeScript ~6.0.3, Vite 8, Tailwind 4, shadcn-svelte 1.8.2 (vega style, neutral base color, lucide icons), npm (`package-lock.json`).
  Static single-page app through `@sveltejs/adapter-static`.
  Types are generated from `backend/openapi.yaml` into `frontend/src/lib/api/schema.d.ts`.
  JSON stays camelCase.
- Images: `python:3.14-slim` for the API, `node:24-slim` for the frontend dev and build stages,
  and `node:24-bookworm` for the lint image.
  `nginxinc/nginx-unprivileged:1.31-alpine` serves the frontend runtime.
  `mcr.microsoft.com/playwright:v1.65.2-noble` runs end-to-end tests.

## Frontend

- The UI is a static single-page app. `frontend/src/routes/+layout.ts` sets `ssr = false` and `prerender = false`. The adapter fallback is `index.html`.
- Do not add `+page.server.ts`, `+server.ts`, or server-side rendering. FastAPI is the only backend.
- Do not add `svelte.config.js`. SvelteKit 3 errors if that file exists.
  The adapter, the `$lib` alias, and the Vite settings live in `frontend/vite.config.ts`.
- Kit 3 removed the built-in `$lib` alias. `vite.config.ts` sets `alias: { $lib: 'src/lib' }`.
- After changing `backend/openapi.yaml`, run `npm run gen:api`.
  That writes `frontend/src/lib/api/schema.d.ts`.
  `openapi-typescript@7.13.0` runs through `npx`, not as a devDependency.
  OpenAPI 3.2.0 is accepted directly.
- Add shadcn-svelte components with the CLI (`app-add-ui-component`). Keep edits to `frontend/src/lib/components/ui/` minimal.
- `components.json` sets the utils alias to `$lib/utils/index`.
  Helpers live in `frontend/src/lib/utils/` next to `index.ts` (`cn` and the `WithElementRef` types).
  New shadcn imports must use `$lib/utils/index` or `$lib/utils/index.js`.
  Do not let the CLI write `$lib/utils.js`.
- Use toasts and `ConfirmDialog`. Do not call `alert()` or `confirm()`.
- TypeScript stays on 6.x until SvelteKit, `svelte-check`, and `typescript-eslint` accept 7.
- Keep the Playwright image tag equal to `@playwright/test`. Both are 1.65.2 today (`mcr.microsoft.com/playwright:v1.65.2-noble`).

## Execution

Run dev, test, lint, and database commands with [`scripts/container.sh`](scripts/container.sh).
Leave Node, npm, uv, Python, and pre-commit uninstalled on the host.

`AITOS_COMPOSE_RUNTIME=docker` or `AITOS_COMPOSE_RUNTIME=opossum` selects the runtime. When unset, the script uses `docker compose` if it runs, otherwise opossum.

The `lint` service is behind the `tools` profile. Enable it with `COMPOSE_PROFILES=tools`.

## Preview

- Frontend: <http://localhost:3001>
- Production frontend: <http://localhost:8080> with `COMPOSE_FILE=docker-compose.dev.yaml:docker-compose.prod.yaml scripts/container.sh up --build`
- Backend and Swagger UI: <http://localhost:3000/>
- Ollama: <http://localhost:11434>
- Tika: <http://localhost:9998>

Docker Compose and opossum both honor `COMPOSE_FILE`.
`scripts/container.sh` takes the subcommand first, so do not pass `-f` to the script.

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
- `frontend/src/routes/` — SvelteKit pages
- `frontend/src/lib/` — API client, shared components, and utilities
- `frontend/e2e/` — Playwright specs
- `frontend/docker/` — Dockerfile targets and `nginx.conf`
- `cli/` — analyzer and builder scripts
- `docker-compose.dev.yaml` — web stack. `scripts/container.sh` loads this when `COMPOSE_FILE` is unset
- `docker-compose.prod.yaml` — production override
- `docker-compose.test.yml` — mock Ollama and the Playwright service
- `docker-compose.cli.yml` — Tika and Ollama for the CLI

## Verification

- Backend unit tests: `scripts/container.sh run --rm backend uv run pytest -m "not integration"`
- Frontend: `scripts/container.sh run --rm --no-deps frontend npm run check`, `npm run lint`, and `npm run test:coverage`
- Full stack, including Playwright: `./run-tests.sh`
- Lint: `COMPOSE_PROFILES=tools scripts/container.sh run --rm lint` (a second run should be clean)
- Workflows: `actionlint` in a container, as described in `app-run-linter`
- Production smoke: `COMPOSE_FILE=docker-compose.dev.yaml:docker-compose.prod.yaml scripts/container.sh up --build`.
  Open <http://localhost:8080>, reload a deep link, and run one analysis.
- UI: <http://localhost:3001> can upload a CV, create a job description, analyze, open a report, toggle dark mode, and reload a direct link. Swagger is at <http://localhost:3000/>

GitHub Actions: [`.github/workflows/tests-app.yml`](.github/workflows/tests-app.yml) and [`.github/workflows/pre-commit.yml`](.github/workflows/pre-commit.yml).

## Skills

- `app-start-dev-server` — start, logs, stop, and rebuild after a lockfile change
- `app-run-tests` — `run-tests.sh`, pytest markers, frontend Vitest, and Playwright
- `app-run-linter` — pre-commit, ruff, ESLint, actionlint
- `app-manage-database` — Alembic upgrade, a new revision, resetting the data volume
- `app-regenerate-api-models` — edit the OpenAPI 3.2 contract, regenerate Pydantic models, and run `gen:api`
- `app-start-cli-services` — Tika and Ollama for the shell tools
- `app-bump-versions` — uv lock and npm, and the ruff-pre-commit rev
- `app-add-ui-component` — add or update shadcn-svelte components
- `tool-bump-versions` — action SHAs, pre-commit revisions, and image tags, including nginx and Playwright
- `tool-commit-changes` — split work into ordered commits on a branch
- `tool-create-pull-request` — open a draft pull request after pre-commit passes, push follow-up commits when one exists, and leave the merge to the user
- `tool-dependency-check` — host git, GitHub CLI, and a container runtime
