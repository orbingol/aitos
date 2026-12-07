# AiToS - Development

The web app and the CLI run from containers.
End users install the wheel. See [Install](README.md#install).
Developers never install the wheel or run `aitos setup` on the host.
`scripts/container.sh` uses Docker Compose when `docker compose version` succeeds, and [opossum](https://suruseas.github.io/opossum/) otherwise.
`AITOS_COMPOSE_RUNTIME=docker` or `AITOS_COMPOSE_RUNTIME=opossum` forces one.

Nothing is installed on the host.
Node.js 26 LTS, Python 3.12, and Ollama run in containers.
Without `COMPOSE_FILE`, both runtimes use `docker-compose.yml` (production).
Dev commands set `COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml`.
For a product overview see [README.md](README.md).

## Guides

- [Backend](#backend) — HTTP routes, scoring, and pytest. Configuration is in [Configuration](#configuration). Model regeneration is in [Model regeneration](#model-regeneration).
- [Frontend development](apps/web/README.dev.md) — routes and shared components. Run, configuration, tests, and npm are in [apps/web/README.md](apps/web/README.md).
- [CLI development](#cli-development) — the `aitos` command, the `cli` service, and the wheel

## Run

```bash
export COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml
scripts/container.sh up --build
scripts/container.sh logs
scripts/container.sh down
```

- Frontend: <http://localhost:3001>
- Backend and Swagger UI: <http://localhost:3000/api/docs> (`/` redirects there). The spec is at `/api/openapi.json` and `/api/openapi.yaml`.
- Ollama: <http://localhost:11434>
- Tika: <http://localhost:9998>
- Production (single entry point): <http://localhost:8080>, with Swagger at `/api/docs`; only port 8080 is published

The web UI is a static SvelteKit app.
Vite serves it in development.
Production serves that build with nginx on port 8080.

The backend entrypoint creates the SQLite database and runs `alembic upgrade head`.
`src/`, `migrations/`, `tests/`, and `openapi.yaml` are bind-mounted.
Development runs `uv run aitos serve --host 0.0.0.0 --port 3000 --reload`.
The runtime image runs `uv run --no-dev aitos serve --host 0.0.0.0 --port 3000`.
Prompt templates in `src/aitos/prompts/` are inside the `src/` mount, so an edit does not need an image rebuild.

To use Ollama on the host, including MLX tags on Apple Silicon, see [Configuration](#configuration).

## Layout

- `src/aitos/` — the FastAPI app and services
- `src/aitos/cli/` — the `aitos` command (analyze, build, setup, serve)
- `migrations/`, `openapi.yaml`, `pyproject.toml`, `uv.lock`
- `tests/` — pytest, including `tests/unit/cli/`
- `.examples/data/` — sample resumes and job descriptions
- `apps/web/` — the SvelteKit UI
- `docker/` — the Dockerfiles, `docker/backend/docker-entrypoint.sh`, and `docker/nginx/nginx.conf`
- `scripts/` — `scripts/container.sh`, `scripts/run-tests.sh`, and `scripts/pre-commit-eslint.sh`
- [src/aitos/prompts/](src/aitos/prompts/) — YAML prompt templates shared by the backend and the CLI
- `docker-compose.yml` — production base, found without `COMPOSE_FILE`. nginx serves the UI on port 8080. Also `lint`, `cli` (profile `tools`), and `ollama-init` (profile `init`)
- `docker-compose.dev.yml` — dev override. The `cli` service uses `aitos-backend:dev` and mounts `./src`
- `docker-compose.test.yml` — mock Ollama and Playwright on top of dev, for `scripts/run-tests.sh`
- `.github/workflows/release.yml` — wheel and sdist on a published GitHub release

## Commands

| Command | What it does |
|---|---|
| `COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh up --build` | Build and start the dev stack |
| `COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh logs` | Tail service logs |
| `COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh down` | Stop and remove containers |
| `COMPOSE_FILE=docker-compose.yml scripts/container.sh up --build` | Production stack. Everything on <http://localhost:8080>; only port 8080 is published |
| `scripts/run-tests.sh` | Mock Ollama, coverage, and Playwright as project `aitos-test`. Dev volumes survive |
| Backend unit tests | The dev-set command is in the block under this table |
| Python matrix (V9) | Unit tests on Python 3.12, 3.13, 3.14, and 3.15. The command is in the block under this table |
| `scripts/container.sh runtime` | Print `docker` or `opossum` |
| `COMPOSE_PROFILES=tools scripts/container.sh run --rm lint` | pre-commit (ruff, ESLint, markdownlint) |
| `COMPOSE_PROFILES=tools scripts/container.sh run --rm cli analyze <resume> <job>` | Runtime-image CLI. Set `AITOS_CLI_DATA` (default `./.examples/data`) |
| `COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml COMPOSE_PROFILES=tools scripts/container.sh run --rm cli analyze <resume> <job>` | Dev-tree CLI |
| `COMPOSE_PROFILES=init OLLAMA_INIT_MODELS="..." scripts/container.sh up ollama-init` | Pull models into the base Ollama volume |

```bash
export COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml
scripts/container.sh run --rm --no-deps -e AITOS_SKIP_TIKA_WAIT=1 \
  backend uv run pytest -m "not integration"
```

Python matrix (V9). For each `v` in 3.12, 3.13, 3.14, and 3.15, run the unit tests in a clean uv image.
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

Without `COMPOSE_FILE`, both runtimes use `docker-compose.yml` (production).
Dev is `COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml`.
The test set is `COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml:docker-compose.test.yml` with `COMPOSE_PROJECT_NAME=aitos-test`. Only `scripts/run-tests.sh` uses that set.
You can put the dev `COMPOSE_FILE` line in a local `.env`; see `.env.example`.
The `up` subcommand starts the stack detached, the same as `docker compose up -d`.
Docker Compose and opossum both honor `COMPOSE_FILE`.
`scripts/container.sh` takes the subcommand first, so do not pass `-f` to the script.

GitHub Actions runs the web app workflow on pushes and pull requests that touch `src/`, `tests/`, `migrations/`, `apps/web/`, `docker/`, Compose files, or `scripts/run-tests.sh`.
The `python-matrix` job installs the `[server]` extra and runs the unit tests on Python 3.12, 3.13, 3.14, and 3.15.
The `wheel` job builds with `SETUPTOOLS_SCM_PRETEND_VERSION=0.0.0` and smoke-tests `python:3.12-slim` and `python:3.15-slim`.
It checks `aitos --version`, `aitos analyze --help`, the prompts resource, that `import fastapi` fails, and that `aitos setup --check` exits non-zero and mentions Ollama.
`.github/workflows/release.yml` builds the wheel and sdist with `uv` and uploads the wheel, the sdist, and `SHA256SUMS` on a published release.
`workflow_dispatch` takes a `version` input and does not upload.
See `.github/workflows/tests-app.yml` and `.github/workflows/release.yml`.

## CLI development

The command lives in `src/aitos/cli/`.
Commands are `analyze`, `build`, `setup`, `serve`, and `--version`.
Config is `$AITOS_HOME/config`, then `$XDG_CONFIG_HOME/aitos`, then `~/.config/aitos`.
Data is `$AITOS_HOME/data`, then `$XDG_DATA_HOME/aitos`, then `~/.local/share/aitos`.
Settings load `aitos.env` from the config directory, then `.env` in the working directory. Later files win. Environment variables win over both.

The Compose service `cli` (profile `tools`) sets the entrypoint to `aitos` and the working directory to `/data`.
The volume is `${AITOS_CLI_DATA:-./.examples/data}`.
Without `COMPOSE_FILE` the image is `aitos-backend:runtime`.
With `COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml` the image is `aitos-backend:dev` and `./src` is mounted.
The service publishes no ports. Production still publishes only port 8080.
`ollama-init` (profile `init`) pulls the models in `OLLAMA_INIT_MODELS`.
The `ollama` service mounts `${OLLAMA_MODELS_PATH:-ollama_data}` at `/root/.ollama`.

Unit tests are in `tests/unit/cli/`. Fixtures are in `tests/fixtures/cli/`. Samples are in `.examples/data/`.
Build and smoke-test the wheel with `app-release-cli-wheel`.
Do not install the wheel or run `aitos setup` on the host. End-user install and setup are in [README.md](README.md#install).

## Backend

Python 3.12 REST API for resume analysis with local Ollama models.
The package requires Python 3.12 or newer (`requires-python >=3.12`). Images use 3.12. CI tests 3.12, 3.13, 3.14, and 3.15.
FastAPI serves the HTTP API. Pydantic models are generated from `openapi.yaml` (OpenAPI 3.2.0).
SQLAlchemy and Alembic own the SQLite database.

The published contract is [openapi.yaml](openapi.yaml) (OpenAPI 3.2.0).
Swagger UI is served from that file at <http://localhost:3000/api/docs> when the backend is running. `/` redirects there.
FastAPI's own schema is not served.

Commands below run from the repository root.

### Layout

- `src/aitos/api/` — class-based routers, error handlers, generated schemas
- `src/aitos/services/` — extraction, prompts, parsing, analysis, health, `errors.py`, `analyzer.py`, and `builder.py`
- `src/aitos/gateways/` — Ollama and Apache Tika clients
- `src/aitos/db/` — models, the database class, repositories
- `src/aitos/utilities/` — shared functions
- `migrations/` — Alembic revisions
- `src/aitos/prompts/` — shared YAML templates inside the `src/` mount
- `tests/` — pytest (`unit` and `integration` markers)

### Run

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh up --build backend
```

Swagger UI is at <http://localhost:3000/api/docs> (`/` redirects there).
The published contract is `openapi.yaml`. FastAPI's own schema is not served.
The spec is at `/api/openapi.json` and `/api/openapi.yaml`.

The container entrypoint waits for Tika, runs `alembic upgrade head`, then starts `aitos serve`.
Development runs `uv run aitos serve --host 0.0.0.0 --port 3000 --reload`.
The runtime image runs `uv run --no-dev aitos serve --host 0.0.0.0 --port 3000`.

### CVs

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/cv` | Upload a CV (`multipart/form-data`) |
| `GET` | `/api/cv` | List CVs, newest first, with text previews |
| `GET` | `/api/cv/{id}` | CV details and the full extracted text |
| `PUT` | `/api/cv/{id}` | Replace the extracted text |
| `DELETE` | `/api/cv/{id}` | Delete a CV |

### Job descriptions

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/jd` | Create a job description |
| `GET` | `/api/jd` | List job descriptions with previews |
| `GET` | `/api/jd/{id}` | Job description details |
| `PUT` | `/api/jd/{id}` | Update the title and text |
| `DELETE` | `/api/jd/{id}` | Delete a job description |

### Analysis and reports

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/analyze` | Analyze a CV against a job description with a chosen model |
| `GET` | `/api/report` | List analysis reports |
| `GET` | `/api/report/{id}` | Report with scores, the human-readable write-up, and the source texts |
| `POST` | `/api/report/{id}/reanalyze` | Run the analysis again with a different model |
| `DELETE` | `/api/report/{id}` | Delete a report |

### Models

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Database, Tika, and Ollama reachability |
| `GET` | `/api/ollama/tags` | Models installed in Ollama |
| `GET` | `/api/ollama/recommended-models` | Suggestions from `src/aitos/prompts/recommended-models.yaml`. With `OLLAMA_MLX=true`, the `apple` alternative replaces `name` |
| `POST` | `/api/ollama/pull` | Pull a model into Ollama |
| `DELETE` | `/api/ollama/delete` | Remove a model from Ollama |

### Scoring

Each analysis asks the model for five scores from 0 to 100, plus a short qualitative report.
The weights are written in [src/aitos/prompts/cv-analyzer-default.yaml](src/aitos/prompts/cv-analyzer-default.yaml).

| Score | Description |
|---|---|
| `parsing_clarity_score` | How completely an ATS can parse the resume |
| `keyword_match_score` | Alignment between the resume and the job description |
| `formatting_safety_score` | Absence of ATS-hostile formatting (tables, columns, graphics) |
| `overall_score` | The model's own holistic assessment |
| `weighted_overall_score` | `0.4 × keyword_match + 0.3 × parsing_clarity + 0.3 × formatting_safety` |

Qualitative fields:

- **Top missing keywords** — terms in the job description that are absent from the resume
- **Technical questions** — job-specific questions the candidate could expect or ask
- **Cultural questions** — culture and values questions drawn from the job description
- **Summary** — one or two sentences

### Tests

Unit tests use an in-process app and do not need Tika or Ollama:

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh run --rm --no-deps -e AITOS_SKIP_TIKA_WAIT=1 backend uv run pytest -m "not integration"
```

The full stack, including integration tests, is `scripts/run-tests.sh` from the repository root.
Against a stack that is already running:

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh exec backend uv run pytest -m integration
```

`tests/unit/test_openapi_spec.py` and `tests/unit/test_openapi_contract.py` check the contract.
Run them after regenerating models, as described in [Model regeneration](#model-regeneration).

## Configuration

The package version comes from the latest git tag (`v1.2.3` becomes `1.2.3`).
With no tag, setuptools-scm uses `1.0.0`.
`scripts/container.sh` and `scripts/run-tests.sh` pass that tag into the image, because the backend build cannot see the repository `.git` directory.

Copy `.env.example` to `.env` when running the API outside Compose, and to `.env` in `apps/web/` when running Vite outside Compose.
Compose sets `DATABASE_URL`, `UPLOADS_DIR`, `TIKA_URL`, and `OLLAMA_URL` itself.

`OLLAMA_MLX=true` returns the `apple` tag from each entry's `alt` list in `src/aitos/prompts/recommended-models.yaml` in place of `name`.
Set it only when `OLLAMA_URL` points at native Ollama on Apple Silicon.
Compose reads `AITOS_OLLAMA_URL` and `AITOS_OLLAMA_MLX`, so a root `.env` does not replace the in-network Ollama URL:

```bash
AITOS_OLLAMA_URL=http://host.docker.internal:11434 AITOS_OLLAMA_MLX=true COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh up
```

`TIKA_ENABLE=false` switches PDF and DOCX uploads to the local pypdf and mammoth extractors.

## Model regeneration

After editing `openapi.yaml`:

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh run --rm backend uv run datamodel-codegen
```

Then run `tests/unit/test_openapi_spec.py` and `tests/unit/test_openapi_contract.py`. Do not edit `src/aitos/api/schemas/generated.py` by hand.
