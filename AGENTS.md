# Agent instructions

## Context

AiToS analyzes resumes against job descriptions with local Ollama models.
The web app is a Python FastAPI backend and a SvelteKit frontend.
The `aitos` package in `src/aitos` serves the API (`[server]` extra) and the CLI, and the CLI ships as a wheel on GitHub Releases.
Edit the source here and run it through containers.

## Guardrails

- Do not assume. Ask when a choice is open. If these instructions conflict with the user prompt, say so and offer options.
- Do not commit unless the user asks. Do not open a pull request on `origin` unless the user asks.
  When asked, open a draft and leave the merge to the user. Never merge a pull request.
- Always use a branch. Do not push to the default branch.
  If the checkout is the default branch, ask whether the agent should create the branch or the user will.
  Verify that the branch exists.
- Do not install software on the host. Use a container. The host tools are Docker Compose or Apple `container` with [opossum](https://suruseas.github.io/opossum/).
- Do not install the `aitos` wheel or run `aitos setup` on the host. Test the wheel in containers (`app-release-cli-wheel`).
- When something fails, report it and suggest how to fix it.
- Keep the final report brief, and include the important details.

## Stack

- Backend: Python 3.12+ (`requires-python >=3.12`; images use 3.12; CI tests 3.12 to 3.15), FastAPI, Pydantic, SQLAlchemy 2, Alembic, uv.
  The published contract is `openapi.yaml` (OpenAPI 3.2.0).
  Generated models are `src/aitos/api/schemas/generated.py`.
- Packaging: the base dependencies are the services and the Typer CLI. The console script is `aitos`.
  The `[server]` extra holds FastAPI, SQLAlchemy, Alembic, aiosqlite, uvicorn, and python-multipart.
  The images install `--extra server`. Prompts are package data in `src/aitos/prompts`.
- Frontend: SvelteKit 3 (Svelte 5), TypeScript ~6.0.3, Vite 8, Tailwind 4, shadcn-svelte 1.8.2 (vega style, neutral base color, lucide icons), npm (`apps/web/package-lock.json`).
  Static single-page app through `@sveltejs/adapter-static`.
  Types are generated from `openapi.yaml` into `apps/web/src/lib/api/schema.d.ts`.
  JSON stays camelCase.
- Images: `python:3.12-slim` for the API, `node:26-slim` for the frontend dev and build stages,
  and `node:26-bookworm` for the lint image.
  `nginxinc/nginx-unprivileged:1.31-alpine` serves the frontend runtime.
  `mcr.microsoft.com/playwright:v1.65.2-noble` runs end-to-end tests.
  Local wheel builds use `ghcr.io/astral-sh/uv:python3.12-bookworm-slim`. GitHub Actions installs uv with the setup-uv action.

## Frontend

- The UI is a static single-page app. `apps/web/src/routes/+layout.ts` sets `ssr = false` and `prerender = false`. The adapter fallback is `index.html`.
- Do not add `+page.server.ts`, `+server.ts`, or server-side rendering. FastAPI is the only backend.
- Do not add `svelte.config.js`. SvelteKit 3 errors if that file exists.
  The adapter and the Vite settings live in `apps/web/vite.config.ts`.
- `#lib` is the alias for `apps/web/src/lib`. `apps/web/package.json` declares it under `imports`.
- After changing `openapi.yaml`, run `npm run gen:api`.
  That writes `apps/web/src/lib/api/schema.d.ts`.
  `openapi-typescript@7.13.0` runs through `npx`, not as a devDependency.
  OpenAPI 3.2.0 is accepted directly.
- Add shadcn-svelte components with the CLI (`app-add-ui-component`). Keep edits to `apps/web/src/lib/components/ui/` minimal.
- `apps/web/components.json` sets the utils alias to `#lib/utils/index`.
  Helpers live in `apps/web/src/lib/utils/` next to `index.ts` (`cn` and the `WithElementRef` types).
  New shadcn imports must use `#lib/utils/index` or `#lib/utils/index.js`.
  Do not let the CLI write `#lib/utils.js`.
- Use toasts and `ConfirmDialog`. Do not call `alert()` or `confirm()`.
- TypeScript stays on 6.x until SvelteKit, `svelte-check`, and `typescript-eslint` accept 7.
- Keep the Playwright image tag equal to `@playwright/test`. Both are 1.65.2 today (`mcr.microsoft.com/playwright:v1.65.2-noble`).

## Execution

Run dev, test, lint, and database commands with [`scripts/container.sh`](scripts/container.sh).
Leave Node, npm, uv, Python, and pre-commit uninstalled on the host.

`AITOS_COMPOSE_RUNTIME=docker` or `AITOS_COMPOSE_RUNTIME=opossum` selects the runtime. When unset, the script uses `docker compose` if it runs, otherwise opossum.

Without `COMPOSE_FILE`, both runtimes use `docker-compose.yml` (production).
Dev is `COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml`.
That set publishes the backend on 3000, the Vite frontend on 3001, Tika on 9998, and Ollama on 11434.
`lint` stays under the `tools` profile and needs no prefix.
Production is `COMPOSE_FILE=docker-compose.yml`, or no `COMPOSE_FILE` at all. It publishes only port 8080.
Tests are `COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml:docker-compose.test.yml` with `COMPOSE_PROJECT_NAME=aitos-test`. Only `scripts/run-tests.sh` uses that set.

`scripts/container.sh` commands: `up` (`--build`, `--foreground`), `run`, `logs`, `ps`, `stop`, `down`, `exec`, `cp`, `config`, and `runtime` (prints `docker` or `opossum`).

The `lint` service is behind the `tools` profile. Enable it with `COMPOSE_PROFILES=tools`.

The `cli` service is behind the `tools` profile. Without `COMPOSE_FILE` it runs the runtime image.
`AITOS_CLI_DATA` is the host directory mounted at `/data`. The default is `./.examples/data`.

```bash
AITOS_CLI_DATA=./.examples/data COMPOSE_PROFILES=tools scripts/container.sh run --rm cli analyze <resume> <job>
```

The dev prefix runs the working tree (`aitos-backend:dev` and a `./src` mount):

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml COMPOSE_PROFILES=tools scripts/container.sh run --rm cli analyze <resume> <job>
```

Config lookup is `$AITOS_HOME/config`, then `$XDG_CONFIG_HOME/aitos`, then `~/.config/aitos`.
Data lookup is `$AITOS_HOME/data`, then `$XDG_DATA_HOME/aitos`, then `~/.local/share/aitos`.
The user env file is `aitos.env` in the config directory, then `.env` in the working directory.
Later files win. Environment variables win over both.

## Preview

Dev set (`COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml`):

- Frontend: <http://localhost:3001>
- Backend and Swagger UI: <http://localhost:3000/api/docs> (`/` redirects there). The frontend proxies the same page at <http://localhost:3001/api/docs>.
- Ollama: <http://localhost:11434>
- Tika: <http://localhost:9998>

`COMPOSE_FILE=docker-compose.yml scripts/container.sh up --build` serves everything on <http://localhost:8080>, with Swagger at `/api/docs`; no other port is published.

Docker Compose and opossum both honor `COMPOSE_FILE`.
`scripts/container.sh` takes the subcommand first, so do not pass `-f` to the script.

Swagger UI is served from `openapi.yaml`.
It uses the 3.2 features Swagger UI renders (`info.summary`, tag `summary` and `description`).
Do not add `QUERY`, `in: querystring`, `itemSchema`, `$self`, or tag `parent` / `kind`.
Keep `servers` relative (`/`) in `openapi.yaml`, so Swagger works on both ports.
The spec is served at `/api/openapi.json` and `/api/openapi.yaml`.

## Surfaces

- `src/aitos/api/` — routers, errors, generated schemas
- `src/aitos/services/` — extraction, prompts, analysis, health, `errors.py`, `analyzer.py`, and `builder.py`
- `src/aitos/gateways/` — Ollama and Tika
- `src/aitos/db/` — models, database, repositories
- `src/aitos/utilities/` — plain functions
- `src/aitos/prompts/` holds the YAML prompt templates, shared by the backend and the CLI
- `src/aitos/cli/` — analyze, build, setup, serve
- `tests/unit/cli/` — CLI unit tests
- `tests/fixtures/cli/` — CLI fixtures
- `.examples/data/` — sample resumes and job descriptions
- `.github/workflows/release.yml` — wheel and sdist on a published GitHub release
- `migrations/` — Alembic
- `apps/web/src/routes/` — SvelteKit pages
- `apps/web/src/lib/` — API client, shared components, and utilities
- `apps/web/e2e/` — Playwright specs
- `docker/` — the Dockerfiles, `docker/backend/docker-entrypoint.sh`, and `docker/nginx/nginx.conf`
- `docker-compose.yml` — production base, found without `COMPOSE_FILE`; also `lint`, `cli` (profile `tools`), and `ollama-init` (profile `init`)
- `docker-compose.dev.yml` — dev override
- `docker-compose.test.yml` — mock Ollama and Playwright on top of dev

## Verification

- Backend unit tests. They include the import-boundaries test: `tests/unit/test_import_boundaries.py` imports the service and gateway
  modules and asserts that FastAPI, SQLAlchemy, Alembic, and Starlette stay out of `sys.modules`.
  CLI unit tests in `tests/unit/cli/` run with that command. Fixtures are in `tests/fixtures/cli/`.

  ```bash
  export COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml
  scripts/container.sh run --rm --no-deps -e AITOS_SKIP_TIKA_WAIT=1 \
    backend uv run pytest -m "not integration"
  ```

- Python matrix (V9). For each `v` in 3.12, 3.13, 3.14, and 3.15, run the unit tests in a clean uv image.
  If that image tag is missing, use `python:$v-slim` and install uv inside the container. The four versions can run in parallel.

  ```bash
  container run --rm -v "$PWD:/src" -w /src \
    -e UV_PROJECT_ENVIRONMENT=/tmp/venv \
    -e SETUPTOOLS_SCM_PRETEND_VERSION=0.0.0 \
    -e AITOS_SKIP_TIKA_WAIT=1 \
    ghcr.io/astral-sh/uv:python$v-bookworm-slim \
    uv run --frozen --extra server --python $v \
    pytest -m "not integration" -p no:cacheprovider
  ```

- Frontend:

  ```bash
  export COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml
  scripts/container.sh run --rm --no-deps frontend \
    sh -c 'npm run check && npm run lint && npm run format:check && npm run test:coverage'
  ```

- Full stack, including Playwright: `scripts/run-tests.sh` (separate `aitos-test` project)
- Lint: `COMPOSE_PROFILES=tools scripts/container.sh run --rm lint` (a second run should be clean)
- Workflows: `actionlint` in a container, as described in `app-run-linter`
- Production smoke: `COMPOSE_FILE=docker-compose.yml scripts/container.sh up --build`.
  Open <http://localhost:8080>, reload a deep link, and run one analysis.
  Open <http://localhost:8080/api/docs>.
- UI: <http://localhost:3001> can upload a CV, create a job description, analyze, open a report, toggle dark mode, and reload a direct link.
  Swagger is at <http://localhost:3000/api/docs>.

GitHub Actions: [`.github/workflows/tests-app.yml`](.github/workflows/tests-app.yml),
[`.github/workflows/pre-commit.yml`](.github/workflows/pre-commit.yml),
and [`.github/workflows/release.yml`](.github/workflows/release.yml).
The `python-matrix` job in `tests-app.yml` runs the unit tests on Python 3.12, 3.13, 3.14, and 3.15.
The `wheel` job builds with `SETUPTOOLS_SCM_PRETEND_VERSION=0.0.0` and smoke-tests `python:3.12-slim` and `python:3.15-slim`.
The checks are `aitos --version`, `aitos analyze --help`, the prompts resource, `import fastapi` failing, and `aitos setup --check` exiting non-zero and mentioning Ollama.
Steps are in `app-release-cli-wheel`.
`release.yml` builds the wheel and sdist with `uv` and uploads the wheel, the sdist, and `SHA256SUMS` on a published release.
`workflow_dispatch` takes a `version` input and does not upload.

## Skills

- `app-start-dev-server` — start, logs, stop, and rebuild after a lockfile change
- `app-run-tests` — `scripts/run-tests.sh`, pytest markers, frontend Vitest, Playwright, and the Python 3.12 to 3.15 matrix
- `app-run-linter` — pre-commit, ruff, ESLint, actionlint
- `app-manage-database` — Alembic upgrade, a new revision, resetting the data volume
- `app-regenerate-api-models` — edit the OpenAPI 3.2 contract, regenerate Pydantic models for Python 3.12, and run `gen:api`
- `app-start-cli-services` — Tika, Ollama, and the `cli` service for the aitos CLI
- `app-release-cli-wheel` — build and smoke-test the CLI wheel in containers, and the GitHub Release flow
- `app-bump-versions` — uv lock and npm, the ruff-pre-commit rev, and where a new dependency goes
- `app-add-ui-component` — add or update shadcn-svelte components
- `tool-bump-versions` — action SHAs, pre-commit revisions, and image tags, including nginx and Playwright
- `tool-commit-changes` — split work into ordered commits on a branch
- `tool-create-pull-request` — open a draft pull request after pre-commit passes, push follow-up commits when one exists, and leave the merge to the user
- `tool-dependency-check` — host git, GitHub CLI, and a container runtime
