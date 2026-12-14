# Agent instructions

## Context

AiToS analyzes resumes against job descriptions. It is local-first, with optional cloud providers.
The web app is a Python FastAPI backend and a SvelteKit frontend.
The `aitos` package in `src/aitos` serves the API (`[server]` extra) and the CLI, and the CLI ships as a wheel on GitHub Releases.
Edit the source here and run it through containers.

## Local instructions (optional)

If an `AGENTS.local.md` file exists at the repository root, agents should also read it as supplementary guidance.

- `AGENTS.local.md` is additive only. It must not override, weaken, or contradict the rules in `AGENTS.md`. If a conflict appears, `AGENTS.md` wins.
- Treat it as personal or machine-local notes (shortcuts, environment quirks, in-flight context).
- If the file is absent, ignore it silently. Do not ask the user to create one.
- A starter template is committed at [`AGENTS.local.md-example`](AGENTS.local.md-example). Copy it to `AGENTS.local.md` and edit it (`cp AGENTS.local.md-example AGENTS.local.md`).

## Guardrails

- Do not assume. Ask when a choice is open. If these instructions conflict with the user prompt, say so and offer options.
- Do not commit unless the user asks. Do not open a pull request on `origin` unless the user asks.
  When asked, open a draft and leave the merge to the user. Never merge a pull request.
- Do not push tags or publish a GitHub release unless the user asks.
  `.github/workflows/publish-wheel.yml` builds and uploads the wheel and the sdist when a release is published.
  A package index publish belongs in that workflow.
- Always use a branch. Do not push to the default branch.
  If the checkout is the default branch, ask whether the agent should create the branch or the user will.
  Verify that the branch exists.
  When the checkout has other work in progress, offer a worktree (`scripts/worktree.sh add`) instead of switching branches.
- Ask before changing anything listed in `.gitignore`.
  Do not edit that pattern, add a negation for it, or stage the path it ignores until the user agrees.
  The ignored path does not have to start with `.`.
  `git add -A`, `git add .`, and `git commit -a` count. Check `git status` first.
- Do not install software on the host. Use a container. The host tools are Docker Compose or Apple `container` with [opossum](https://suruseas.github.io/opossum/).
- Do not install the `aitos` wheel or run `aitos setup` on the host. Test the wheel in containers (`app-build-cli-wheel`).
- When something fails, report it and suggest how to fix it.
- Keep the final report brief, and include the important details.
- Never log, return, or commit provider keys. Keys come from files only.

## Stack

- Backend: Python 3.12+ (`requires-python >=3.12`; images use 3.12; CI tests 3.12 to 3.15), FastAPI, Pydantic, SQLAlchemy 2, Alembic, uv.
  The OpenAI-compatible gateway is plain `httpx` (`GET /v1/models` and a non-streaming `POST /v1/chat/completions`).
  The published contract is `contracts/openapi.yaml` (OpenAPI 3.2.0).
  Generated models are `src/aitos/api/schemas/generated.py`.
- Packaging: the base dependencies are the services and the Typer CLI. The console script is `aitos`.
  The `[server]` extra holds FastAPI, SQLAlchemy, Alembic, aiosqlite, uvicorn, and python-multipart.
  The images install `--extra server`. Prompts are package data in `src/aitos/prompts`.
- Frontend: SvelteKit 3 (Svelte 5), TypeScript ~6.0.3, Vite 8, Tailwind 4, shadcn-svelte 1.8.2 (vega style, neutral base color, lucide icons), npm (`apps/web/package-lock.json`).
  Static single-page app through `@sveltejs/adapter-static`.
  Types are generated from `contracts/openapi.yaml` into `apps/web/src/lib/api/schema.d.ts`.
  JSON stays camelCase.
- Images: `python:3.12-slim` for the API and the docs image, `node:26-slim` for the frontend dev and build stages,
  and `node:26-bookworm` for the lint image.
  `nginxinc/nginx-unprivileged:1.31-alpine` serves the frontend runtime and the docs runtime.
  `mcr.microsoft.com/playwright:v1.65.2-noble` runs end-to-end tests.
  Local wheel builds use `ghcr.io/astral-sh/uv:python3.12-bookworm-slim`. GitHub Actions installs uv with the setup-uv action.
- Docs: Sphinx and Furo. Pages are in `docs/aitos/`. The `docs` group holds the Sphinx packages. `poethepoet` is in the `dev` group.

## Docstrings

Google style, enforced by ruff `D`. `D107` is ignored because `__init__` arguments live on the class docstring.
Every module, class, and public function in `src/aitos/` gets one. `src/aitos/api/schemas/generated.py` stays excluded.
`tests/` and `src/aitos/migrations/` ignore `D`.

## Frontend

- The UI is a static single-page app. `apps/web/src/routes/+layout.ts` sets `ssr = false` and `prerender = false`. The adapter fallback is `index.html`.
- Do not add `+page.server.ts`, `+server.ts`, or server-side rendering. FastAPI is the only backend.
- Do not add `svelte.config.js`. SvelteKit 3 errors if that file exists.
  The adapter and the Vite settings live in `apps/web/vite.config.ts`.
- `#lib` is the alias for `apps/web/src/lib`. `apps/web/package.json` declares it under `imports`.
- After changing `contracts/openapi.yaml`, run `npm run gen:api`.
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

Agents run every command through [`scripts/container.sh`](scripts/container.sh) and install nothing on the host.
People working from source may use `uv run poe`; see [`docs/aitos/development/uv-and-poe.rst`](docs/aitos/development/uv-and-poe.rst).

`AITOS_COMPOSE_RUNTIME=docker` or `AITOS_COMPOSE_RUNTIME=opossum` selects the runtime. When unset, the script uses `docker compose` if it runs, otherwise opossum.

Without `COMPOSE_FILE`, both runtimes use `docker-compose.yml` (production).
Dev is `COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml`.
That set publishes the backend on 3000, the Vite frontend on 3001, the docs service on 3002, Tika on 9998, and Ollama on 11434.
A worktree adds `100 * slot` to those ports. See Worktrees.
Commands for the backend, the frontend, and end-to-end tests set `COMPOSE_FILE`.
`cli` and `ollama-init` may omit it when they use the production image.
`COMPOSE_PROFILES=tools` makes `scripts/container.sh` append `docker-compose.tools.yml` before the worktree file.
`AITOS_HOST_OLLAMA=1` (or `uv run poe up --host-ollama` / `cli --host-ollama`) appends `docker-compose.host-ollama.yml`: Compose Ollama stays off, Tika stays on, and the API/CLI use host Ollama (`host.docker.internal`, or the Compose network gateway under opossum when `AITOS_OLLAMA_URL` is unset). Set `AITOS_OLLAMA_MLX=true` for Apple MLX tags.
That file holds the `lint` service. The documented lint command stays `COMPOSE_PROFILES=tools scripts/container.sh run --rm lint`.
The dev docs service is part of the dev set, so commands that start the dev stack keep the dev prefix.
Production is `COMPOSE_FILE=docker-compose.yml`, or no `COMPOSE_FILE` at all. It publishes only port 8080.
Tests are `COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml:docker-compose.test.yml` with `COMPOSE_PROJECT_NAME=aitos-test`
(`aitos-test-<name>` in a worktree). Only `scripts/run-tests.sh` uses that set. The test set publishes no host ports.
Before `up`, that script writes a dummy key. `docker-compose.test.yml` mounts it for the provider-key check.

`scripts/container.sh` commands: `up` (`--build`, `--foreground`), `run`, `logs`, `ps`, `stop`, `down`, `exec`, `cp`, `config`, and `runtime` (prints `docker` or `opossum`).

The `lint` service is behind the `tools` profile, in `docker-compose.tools.yml`. Enable it with `COMPOSE_PROFILES=tools`.

The `cli` service is behind the `tools` profile. Without `COMPOSE_FILE` it runs the runtime image.
`AITOS_CLI_DATA` is the host directory mounted at `/data`. When it is unset, Compose uses the `cli_data` volume.

```bash
AITOS_CLI_DATA=./my-files COMPOSE_PROFILES=tools scripts/container.sh run --rm cli analyze <resume> <job>
```

The dev prefix runs the working tree (`aitos-backend:dev` and a `./src` mount):

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml COMPOSE_PROFILES=tools scripts/container.sh run --rm cli analyze <resume> <job>
```

Config lookup is `$AITOS_HOME/config`, then `$XDG_CONFIG_HOME/aitos`, then `~/.config/aitos`.
Data lookup is `$AITOS_HOME/data`, then `$XDG_DATA_HOME/aitos`, then `~/.local/share/aitos`.
The user env file is `aitos.env` in the config directory. `.env-example` is the tracked template.
A `.env` in the working directory overrides `aitos.env`. That file is gitignored.
Later files win. Environment variables win over both.

## Worktrees

`scripts/worktree.sh` keeps parallel checkouts off the main checkout's Compose project, ports, and image tags.
Worktrees live at `<main-root>/.worktree/<name>`.
`<name>` is the branch name, lowercased, with every character outside `[a-z0-9-]` replaced by `-`, runs collapsed, and the result cut to 40 characters.

- `scripts/worktree.sh add <branch> [<base>]` creates the worktree. `<base>` defaults to `origin/main`.
  An existing local branch is checked out as-is. A new branch is created with `--no-track`, so a plain `git push` does not target `main`.
- `scripts/worktree.sh init [<path>]` writes `.env.worktree` for a linked worktree, including one created outside this script.
  It refuses the main checkout. When the file already exists, it prints the file and leaves it.
- `scripts/worktree.sh list` prints each checkout's path, branch, slot, backend port, frontend port, and whether it is dirty.
- `scripts/worktree.sh remove <name|path> [--keep-volumes]` stops that checkout's dev project and its `aitos-test-<name>` test project, then runs `git worktree remove`.
  It does not delete the branch. `--keep-volumes` leaves the Compose volumes in place.

Slot 0 is the main checkout and keeps ports 3000, 3001, 3002, 9998, 11434, and 8080.
Slot N (1 through 9) adds `100 * N` to those ports.
`.env.worktree` sets `COMPOSE_PROJECT_NAME=aitos-<name>` and `AITOS_IMAGE_SUFFIX=-<name>`.
`scripts/container.sh` exports those values when they are unset, so the caller's environment wins.
When `COMPOSE_PROFILES` contains `tools`, it appends `docker-compose.tools.yml` before the worktree file.
A linked worktree always appends `docker-compose.worktree.yml`, which mounts the git common dir into `backend` and `cli`.
The `lint` mount is `docker-compose.worktree-lint.yml`, appended only with the tools profile.
opossum rejects an imageless `lint` service even when its profile is off, so that mount stays in its own file.

`scripts/run-tests.sh` uses project `aitos-test-<name>` in a worktree.
The test set publishes no host ports. The script probes containers with `exec`.

Set `OLLAMA_MODELS_PATH` to a host directory before `init` or `add` to share models across checkouts.
The helper writes it into `.env.worktree`.
Without it, each project keeps its own `ollama_data` volume.
Do not give that volume a fixed `name:`. `run-tests.sh` and CI call `down -v`.

- At the start of a task, run `git rev-parse --show-toplevel` and `git worktree list`. Treat the top-level directory as the only workspace.
- Never edit, run, or `git` against the main checkout or another worktree.
- Run `scripts/container.sh` from the worktree root.
- Use the worktree's ports for previews.
- Never `rm -rf` a worktree. Use `scripts/worktree.sh remove`.
- Never run `git worktree prune` or `git gc` inside a container.
- Never copy `.env` or `.secrets/` into a worktree.
- Never pass `--show` or `--open` to `scripts/worktree.sh`, and never run a VS Code-compatible editor with `--add`, `--remove`, or `-n`, unless the user asks.
  Those commands change the user's windows and can interrupt running tasks.
  To show the user a worktree, print the command for them to run.
- Do the work in a window whose only root is the worktree.
  In a window with several root folders (for example `aitos.code-workspace`), check which root a path belongs to before editing.
- Ad hoc `container run -v "$PWD:/src"` commands that need git inside the container must also mount `"$(git rev-parse --path-format=absolute --git-common-dir)"` at the same path.

## Preview

Dev set (`COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml`):

- Frontend: <http://localhost:3001>
- Backend and Swagger UI: <http://localhost:3000/api/docs> (`/` redirects there). The frontend proxies the same page at <http://localhost:3001/api/docs>.
- Docs: <http://localhost:3002>
- Ollama: <http://localhost:11434>
- Tika: <http://localhost:9998>

A worktree serves the same paths on the ports in `.env.worktree`.

`COMPOSE_FILE=docker-compose.yml scripts/container.sh up --build` serves everything on <http://localhost:8080>.
Swagger is at `/api/docs`. The guide is at <http://localhost:8080/docs/>. No other port is published.

Docker Compose and opossum both honor `COMPOSE_FILE`.
`scripts/container.sh` takes the subcommand first, so do not pass `-f` to the script.

Swagger UI is served from `contracts/openapi.yaml`.
It uses the 3.2 features Swagger UI renders (`info.summary`, tag `summary` and `description`).
Do not add `QUERY`, `in: querystring`, `itemSchema`, `$self`, or tag `parent` / `kind`.
Keep `servers` relative (`/`) in `contracts/openapi.yaml`, so Swagger works on both ports.
The spec is served at `/api/openapi.json` and `/api/openapi.yaml`.

## Surfaces

- `src/aitos/api/` — routers, errors, generated schemas
- `src/aitos/services/` — extraction, prompts, analysis, health, `errors.py`, `analyzer.py`, `builder.py`, and `providers.py`
- `src/aitos/gateways/` — Ollama, Tika, `llm.py`, and `openai_compat.py`
- `src/aitos/db/` — models, database, repositories
- `src/aitos/utilities/` — plain functions
- `src/aitos/prompts/` holds the YAML prompt templates, shared by the backend and the CLI
- `src/aitos/cli/` — analyze, generate, config, setup, db, serve
- `tests/unit/cli/` — CLI unit tests. They write resume and job text from `tests/_fixtures/texts.py`
- `.github/workflows/publish-wheel.yml` — wheel and sdist on a published GitHub release
- `.github/workflows/publish-docs.yml` — `/docs/dev`, `/docs/latest`, and `/docs/vX.Y.Z` on GitHub Pages through a `gh-pages` branch. Older versions are never deleted
- `.github/workflows/zizmor.yml` — zizmor SARIF upload to the Security tab
- `.github/zizmor.yml` — hash-pin policy for every action
- `.github/dependabot.yml` — weekly grouped GitHub Actions updates with a 7-day cooldown
- `contracts/openapi.yaml` — the published OpenAPI 3.2 contract
- `src/aitos/migrations/` — Alembic revisions packaged with the wheel. `aitos db create` and `aitos db upgrade` apply them
- `apps/web/src/routes/` — SvelteKit pages
- `apps/web/src/lib/` — API client, shared components, and utilities
- `apps/web/e2e/` — Playwright specs
- `docs/` — Sphinx guide and API reference (`docs/aitos/`), `docs/conf.py`, and `docs/Makefile`
- `docker/` — the Dockerfiles, `docker/backend/docker-entrypoint.sh`, and `docker/nginx/nginx.conf`
- `docker-compose.yml` — production base, found without `COMPOSE_FILE`; also `cli` (profile `tools`) and `ollama-init` (profile `init`)
- `docker-compose.tools.yml` — `lint` service and its volumes (profile `tools`). `scripts/container.sh` appends it when `COMPOSE_PROFILES` contains `tools`
- `docker-compose.dev.yml` — dev override
- `docker-compose.host-ollama.yml` — host Ollama (Compose `ollama` off). Appended when `AITOS_HOST_OLLAMA=1`
- `docker-compose.config.yml` — OpenAI-compatible settings included by `docker-compose.yml`. The API key stays a commented secret
- `docker-compose.test.yml` — mock Ollama, `tests/mock_openai/`, Playwright, and the dummy-key mount `scripts/run-tests.sh` writes. The test set publishes no host ports
- `docker-compose.worktree.yml` — mounts the git common dir into `backend` and `cli` for a linked worktree. `scripts/container.sh` appends it
- `docker-compose.worktree-lint.yml` — mounts that directory into `lint`. Appended after the tools file when `COMPOSE_PROFILES` contains `tools`
- `scripts/worktree.sh` — add, init, list, and remove git worktrees

## Verification

- Backend unit tests. They include the import-boundaries test: `tests/unit/test_import_boundaries.py` imports the service and gateway
  modules and asserts that FastAPI, SQLAlchemy, Alembic, and Starlette stay out of `sys.modules`.
  CLI unit tests in `tests/unit/cli/` run with that command. They write resume and job text from `tests/_fixtures/texts.py`.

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
- Docs build (V11), as described in `app-build-docs`.
  The image is `ghcr.io/astral-sh/uv:python3.14-bookworm` because it ships `make`.
  `SPHINXOPTS` is `-W --keep-going`. The shell runs `uv sync --frozen --all-extras` and then `uv run poe docs`.

  ```bash
  container run --rm -v "$PWD:/src" -w /src \
    -e UV_PROJECT_ENVIRONMENT=/tmp/venv \
    -e SETUPTOOLS_SCM_PRETEND_VERSION=0.0.0 \
    -e SPHINXOPTS="-W --keep-going" \
    ghcr.io/astral-sh/uv:python3.14-bookworm \
    sh -c 'uv sync --frozen --all-extras && uv run poe docs'
  ```

- Workflows: `actionlint` in a container, as described in `app-run-linter`
- zizmor: the pre-commit hooks fail on medium severity and medium confidence or higher, and on any pedantic finding in `publish-wheel.yml` or `publish-docs.yml`.
  `.github/workflows/zizmor.yml` uploads every finding to the Security tab. Run the offline audit as described in `app-run-linter`.
- Production smoke: `COMPOSE_FILE=docker-compose.yml scripts/container.sh up --build`.
  Open <http://localhost:8080>, reload a deep link, and run one analysis.
  Open <http://localhost:8080/api/docs> and <http://localhost:8080/docs/>.
- UI: <http://localhost:3001> can upload a CV, create a job description, analyze, open a report, toggle dark mode, and reload a direct link.
  Swagger is at <http://localhost:3000/api/docs>.

GitHub Actions: [`.github/workflows/tests-app.yml`](.github/workflows/tests-app.yml),
[`.github/workflows/build-package.yml`](.github/workflows/build-package.yml),
[`.github/workflows/tests-wheel.yml`](.github/workflows/tests-wheel.yml),
[`.github/workflows/pre-commit.yml`](.github/workflows/pre-commit.yml),
[`.github/workflows/build-docs.yml`](.github/workflows/build-docs.yml),
[`.github/workflows/publish-wheel.yml`](.github/workflows/publish-wheel.yml),
[`.github/workflows/publish-docs.yml`](.github/workflows/publish-docs.yml),
and [`.github/workflows/zizmor.yml`](.github/workflows/zizmor.yml).
The `build` job in `build-package.yml` builds one wheel with `SETUPTOOLS_SCM_PRETEND_VERSION=0.0.0`.
The `test` job installs that wheel and runs the unit tests on Python 3.12, 3.13, 3.14, and 3.15.
`tests-wheel.yml` is called from that workflow. Its `test` job installs the same wheel on `python:3.12-slim`, `python:3.13-slim`, `python:3.14-slim`, and `python:3.15-slim`.
Each matrix cell runs the smoke checks (`aitos --version`, `aitos analyze --help`, the prompts resource,
`import fastapi` failing, and `aitos setup --check` exiting non-zero and mentioning Ollama), then the
CLI subprocess suite against mock Ollama, mock OpenAI, and Tika.
`app-build-cli-wheel` runs those checks locally, plus a check of the wheel's files, license, and metadata against the source tree.
`publish-wheel.yml` builds the wheel and sdist with `uv` and uploads the wheel, the sdist, and `SHA256SUMS` with `gh release upload` on a published release.
`publish-docs.yml` publishes `/docs/dev`, `/docs/latest`, and `/docs/vX.Y.Z` to GitHub Pages through a `gh-pages` branch and never deletes older versions.
`zizmor.yml` runs the online audits and uploads SARIF. It does not fail the workflow on findings.
`.github/dependabot.yml` opens one grouped pull request a week for the action pins, after a 7-day cooldown.
`workflow_dispatch` takes a `version` input and does not upload.

## Skills

- `app-start-dev-server` — start, logs, stop, and rebuild after a lockfile change. The dev set includes the docs service on port 3002
- `app-run-tests` — `scripts/run-tests.sh`, pytest markers, frontend Vitest, Playwright, and the Python 3.12 to 3.15 matrix
- `app-run-linter` — pre-commit, ruff `D`, doc8, ESLint, actionlint, zizmor
- `app-build-docs` — build the Sphinx guide through V11, serve it on port 3002 and at `/docs/`, add a page, and follow the Google docstring rules
- `app-manage-database` — Alembic upgrade, a new revision, resetting the data volume
- `app-regenerate-api-models` — edit the OpenAPI 3.2 contract, regenerate Pydantic models for Python 3.12, and run `gen:api`
- `app-start-cli-services` — Tika, Ollama, and the `cli` service for the aitos CLI
- `app-build-cli-wheel` — build the wheel and sdist in a container, check their files against the source tree and `MANIFEST.in`, and smoke-test the CLI
 on Python 3.12 to 3.15
- `app-bump-versions` — uv lock and npm, the `docs` group, `poethepoet` in `dev`, the ruff-pre-commit rev, and where a new dependency goes
- `app-add-ui-component` — add or update shadcn-svelte components
- `tool-bump-versions` — action SHAs (including `build-docs.yml`), pre-commit revisions, and image tags, including `docker/Dockerfile.docs`, nginx, and Playwright
- `tool-commit-changes` — split work into ordered commits on a branch
- `tool-create-pull-request` — open a draft pull request after pre-commit passes, push follow-up commits when one exists, and leave the merge to the user
- `tool-dependency-check` — host git, GitHub CLI, and a container runtime
- `tool-manage-worktrees` — create, initialize, list, and remove git worktrees and their Compose slots
