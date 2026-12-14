# AiToS - Development

This document explains how to run and check this repository from source:
the FastAPI API, SvelteKit UI, Sphinx docs, and `aitos` CLI.
For a production-style try-out without uv, see [README.md](README.md).

## Requirements

### Container runtime

Install [Docker](https://docs.docker.com/get-docker/), or Apple Container with
[opossum](https://suruseas.github.io/opossum/).

#### Apple Container resources

Each container runs in its own lightweight VM. The stock defaults
(`[container]` 4 CPUs / 1 GB, `[build]` 2 CPUs / 2 GB) are often too low for
this repo (image builds, Tika, Vite, and Sphinx at once). Edit the user
config documented by Apple Container, then restart:

```bash
mkdir -p ~/.config/container
# Edit ~/.config/container/config.toml — see Apple's guide:
# https://github.com/apple/container/blob/main/docs/tutorials/container-system-config-tutorial.md

# Example for an 18-core / 24 GB Apple device
# leaves headroom for macOS and host Ollama / MLX:
#
#   [container]
#   cpus = 4
#   memory = "4gb"
#
#   [build]
#   cpus = 6
#   memory = "8gb"

container system stop
container system start
container system property list
opossum doctor
```

Prefer host Ollama (`--host-ollama`) when you run large MLX models so model RAM
stays on the Mac instead of inside a container VM.

### uv

Install [uv](https://docs.astral.sh/uv/) and work from the repository root.

### Poe

[Poe the Poet](https://poethepoet.natn.io/) tasks live in
[`.poe_tasks.toml`](.poe_tasks.toml). Sync the checkout, then run tasks with
`uv run poe`. List tasks and flags with `uv run poe --help`.

```bash
uv sync --all-extras
```

### Development ports

Dev publishes the UI, API, docs, Ollama, and Tika on their own ports. It does
not start nginx. With `--host-ollama`, Compose Ollama (and its host port) stay
off.

### Agents

Agents keep using `scripts/container.sh` and install nothing on the host.

## Bringing up the development stack

Start the detached stack, watch logs, then stop it when you are done.

```bash
uv run poe up
uv run poe logs --follow
uv run poe down
```

- Frontend: <http://localhost:3001>
- Backend and Swagger UI: <http://localhost:3000/api/docs>
- Guide: <http://localhost:3002>
- Ollama: <http://localhost:11434>
- Tika: <http://localhost:9998>

`uv run poe up` returns after the containers start. `--build` rebuilds images
first. `--setup` pulls Ollama models after start (optional `--models`). Without
`--setup`, `up` prints the pull command.

```bash
uv run poe setup-ollama
uv run poe setup-ollama --models "gemma4:e4b"
uv run poe ollama-signin
```

### Host Ollama

Keep Tika (and the rest of the stack) in Compose, and use Ollama on the host
— including MLX on Apple Silicon:

```bash
uv run poe up --host-ollama
# Apple Silicon MLX tags (optional; also set in .env):
#   export AITOS_OLLAMA_MLX=true
ollama pull gemma4:e4b-mlx
```

`AITOS_HOST_OLLAMA=1` (set by `--host-ollama`) appends
`docker-compose.host-ollama.yml`. The API and CLI default to
`http://host.docker.internal:11434`. Pull models on the host; `--setup` and
`poe setup-ollama` are skipped or refused in this mode.

CLI against the same setup:

```bash
AITOS_CLI_DATA=./.examples/data \
  uv run poe cli --host-ollama analyze cv1.docx job2.txt --model gemma4:e4b-mlx
```

`docker-compose.yml` includes `docker-compose.config.yml` for OpenAI-compatible
settings. The URL is empty unless you edit it, and the API key stays a commented
Compose secret. The test stack (`scripts/run-tests.sh` / `uv run poe test-stack`)
writes a dummy key and mounts it so the key stays out of the API, logs, and
container environment.

The dev API process is `uv run aitos serve --host 0.0.0.0 --port 3000 --reload`.
The runtime image uses `uv run --no-default-groups` and does not pass `--reload`.

## Bringing up the production stack

`uv run poe up --prod` is a different stack. nginx is the only published port
(`:8080`). The UI, API, and docs stay on the Compose network.

```bash
uv run poe up --prod
uv run poe setup-ollama
uv run poe down --prod
```

Host Ollama:

```bash
uv run poe up --prod --host-ollama
uv run poe down --prod --host-ollama
```

- Site: <http://localhost:8080/>
- API docs: <http://localhost:8080/api/docs>
- Guide: <http://localhost:8080/docs/>

`--build` and `--setup` work here too. `uv run poe down --prod` stops this
stack. `uv run poe down` does not.

## Checks

```bash
uv run poe test
uv run poe pre-commit
uv run poe docs
```

Frontend checks stay in the frontend image (or `apps/web` with npm). Against a
running stack:

```bash
uv run poe test-stack
```

The frontend notes stay in [apps/web/README.md](apps/web/README.md) and [apps/web/README.dev.md](apps/web/README.dev.md).
