# AiToS - Development

Use this when you change a checkout. The product start is [README.md](README.md).
The long form is [docs/aitos/development/](docs/aitos/development/).

Agents run every command through `scripts/container.sh` and install nothing on the host.
From a source checkout, run `uv sync --all-extras`, then `uv run poe`.
See [uv and poe](docs/aitos/development/uv-and-poe.rst).

## Dev stack

```bash
export COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml
scripts/container.sh up --build
```

- Frontend: <http://localhost:3001>
- Backend and Swagger UI: <http://localhost:3000/api/docs>
- Guide: <http://localhost:3002>
- Ollama: <http://localhost:11434>
- Tika: <http://localhost:9998>

`scripts/container.sh down` stops that set.
Production is `docker compose up --build -d` and publishes only <http://localhost:8080>, with the guide at <http://localhost:8080/docs/>.

`docker-compose.yml` includes `docker-compose.config.yml`.
That file holds the OpenAI-compatible settings.
The URL is empty unless you edit it, and the API key stays a commented Compose secret.
The test file `docker-compose.test.yml` adds `mock-openai` from `tests/mock_openai` and points `OPENAI_COMPAT_URL` at it.
`scripts/run-tests.sh` writes a dummy key before `up`.
`docker-compose.test.yml` mounts it so the test stack can check that the key stays out of the API, the logs, and the container environment.
`uv run poe ollama-signin` signs the running `ollama` service in to Ollama Cloud.

The dev API process is `uv run aitos serve --host 0.0.0.0 --port 3000 --reload`.
The runtime image uses `uv run --no-default-groups` and does not pass `--reload`.

## Checks

Unit tests:

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh run --rm --no-deps backend uv run pytest -m "not integration"
```

Frontend:

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh run --rm --no-deps frontend sh -c 'npm run check && npm run lint && npm run test'
```

Pre-commit, including doc8 and ruff `D`:

```bash
COMPOSE_PROFILES=tools scripts/container.sh run --rm lint
```

Run the full stack, including Playwright, with `scripts/run-tests.sh`.
Build the docs with `uv run poe docs` from a source checkout, or open the `docs` service on port 3002.

## Where the rest lives

- [Containers](docs/aitos/development/docker.rst) — Compose sets, ports, and profiles
- [Testing](docs/aitos/development/testing.rst) — pytest, the frontend, Playwright, and the Python matrix
- [API contract](docs/aitos/development/api-contract.rst) — `contracts/openapi.yaml` and generated models
- [Database](docs/aitos/development/database.rst) — SQLite and Alembic
- [Documentation](docs/aitos/development/docs.rst) — Sphinx and the Google docstring rules
- [Release](docs/aitos/development/release.rst) — building the wheel in a container

The frontend notes stay in [apps/web/README.md](apps/web/README.md) and [apps/web/README.dev.md](apps/web/README.dev.md).
