# AiToS - Development

The web app and the CLI run from containers.
`scripts/container.sh` uses Docker Compose when `docker compose version` succeeds, and [opossum](https://suruseas.github.io/opossum/) otherwise.
`AITOS_COMPOSE_RUNTIME=docker` or `AITOS_COMPOSE_RUNTIME=opossum` forces one.

Nothing is installed on the host. For a product overview see [README.md](README.md).

## Guides

- [Backend development](backend/README.dev.md) — HTTP routes, scoring, and pytest. Configuration and model regeneration are in [backend/README.md](backend/README.md).
- [Frontend development](frontend/README.dev.md) — screens and components. Run, configuration, tests, and Yarn are in [frontend/README.md](frontend/README.md).
- [CLI](cli/README.md) — analyzer and builder scripts

## Run

```bash
scripts/container.sh up --build
scripts/container.sh logs
scripts/container.sh down
```

- Frontend: <http://localhost:3001>
- Backend and Swagger UI: <http://localhost:3000>
- Ollama: <http://localhost:11434>
- Tika: <http://localhost:9998>

The backend entrypoint creates the SQLite database and runs `alembic upgrade head`.
Source, `prompts/`, migrations, and `openapi.yaml` are bind-mounted, and uvicorn reloads, so a prompt edit does not need an image rebuild.

To use Ollama on the host, including MLX tags on Apple Silicon, see [backend/README.md](backend/README.md).
If this checkout previously ran the Node backend, remove the old volumes once.
The command and the volume names are in [README.md](README.md).

## Layout

- `backend/` — FastAPI API
- `frontend/` — React UI
- `cli/` — analyzer and builder scripts
- [prompts/](prompts/) — YAML prompt templates shared by the backend and the CLI. `backend/prompts` and `cli/prompts` are symlinks
- `scripts/container.sh` — Docker Compose or opossum
- `docker-compose.yml` — web stack
- `docker-compose.cli.yml` — Tika and Ollama for the CLI
- `docker-compose.test.yml` — mock Ollama for `./run-tests.sh`

## Commands

| Command | What it does |
|---|---|
| `scripts/container.sh up --build` | Build and start the stack |
| `scripts/container.sh logs` | Tail service logs |
| `scripts/container.sh down` | Stop and remove containers |
| `./run-tests.sh` | Full stack with mock Ollama, then backend and frontend coverage |
| `COMPOSE_PROFILES=tools scripts/container.sh run --rm lint` | pre-commit (ruff, ESLint, markdownlint) |

GitHub Actions runs the web app workflow on pushes and pull requests that touch the backend, frontend, Compose files, or `run-tests.sh`. See `.github/workflows/tests-app.yml`.
