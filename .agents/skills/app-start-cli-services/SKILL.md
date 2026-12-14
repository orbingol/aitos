---
name: app-start-cli-services
description: >-
  Starts Tika and Ollama and runs the aitos CLI in the cli compose service, including the model prefetch.
  Use when running aitos analyze or aitos generate, or when pulling models for the CLI.
---

# CLI services

From the repository root. Use `scripts/container.sh`. Leave the wheel off the host.

The `cli` service is profile `tools` in `docker-compose.yml`. Entrypoint is `aitos`. Working directory is `/data`.
The volume is `${AITOS_CLI_DATA:-cli_data}`.
It sets `TIKA_URL` to `http://tika:9998` and `OLLAMA_URL` / `OLLAMA_MLX` from `AITOS_OLLAMA_URL` / `AITOS_OLLAMA_MLX` (defaults `http://ollama:11434` and `false`).
It depends on Tika (healthy) and Ollama (started), unless `AITOS_HOST_OLLAMA=1` appends `docker-compose.host-ollama.yml` (Tika only; host Ollama). It publishes no ports.
Without `COMPOSE_FILE` the image is `aitos-backend:runtime`.
`COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml` uses `aitos-backend:dev` and mounts `./src`.
Production still publishes only port 8080.

End users run `aitos setup` on their own machine. The agent never installs the wheel or runs `aitos setup` on the host.

## Start

Production images, for the runtime `cli` service:

```bash
COMPOSE_FILE=docker-compose.yml scripts/container.sh up tika ollama
```

Working tree:

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml scripts/container.sh up tika ollama
```

## Run the CLI

`AITOS_CLI_DATA` is the host directory mounted at `/data`. When it is unset, Compose uses the `cli_data` volume.

Runtime image:

```bash
AITOS_CLI_DATA=./my-files COMPOSE_PROFILES=tools scripts/container.sh run --rm cli analyze my_cv.docx job_desc.txt
```

```bash
COMPOSE_PROFILES=tools scripts/container.sh run --rm cli generate . job_desc.txt
```

Working tree:

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml COMPOSE_PROFILES=tools scripts/container.sh run --rm cli analyze my_cv.docx job_desc.txt
```

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml COMPOSE_PROFILES=tools scripts/container.sh run --rm cli generate . job_desc.txt
```

`run` starts Tika and Ollama when they are not already up.

### Host Ollama

```bash
AITOS_HOST_OLLAMA=1 AITOS_OLLAMA_MLX=true AITOS_CLI_DATA=./my-files \
  COMPOSE_PROFILES=tools scripts/container.sh run --rm cli \
  analyze my_cv.docx job_desc.txt --model gemma4:e4b-mlx
```

Or `uv run poe cli --host-ollama analyze ...`. Pull models on the host. Do not start Compose `ollama`.

## Prefetch models

`ollama-init` is profile `init` on `docker-compose.yml`. `OLLAMA_INIT_MODELS` is a space-separated model list.
When it is unset, the service pulls `gemma4:31b`.

```bash
COMPOSE_PROFILES=init OLLAMA_INIT_MODELS="gemma4:31b" scripts/container.sh up ollama-init
```

## Model store

The base `ollama` service mounts `${OLLAMA_MODELS_PATH:-ollama_data}` at `/root/.ollama`.

```bash
OLLAMA_MODELS_PATH="$HOME/.ollama" COMPOSE_FILE=docker-compose.yml scripts/container.sh up ollama
```

The dev set publishes Ollama on port 11434. Set the same variable with `COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml`.

## Providers

`aitos analyze` and `aitos generate` take `--provider`. The default id is `ollama`. An unknown id exits non-zero.

The CLI reads `OPENAI_COMPAT_URL`, `OPENAI_COMPAT_LABEL`, `OPENAI_COMPAT_REMOTE`, and `OPENAI_COMPAT_API_KEY_FILE` from `aitos.env`.
The key is a file path. A suggested path is `$XDG_CONFIG_HOME/aitos/secrets/openai_compat_api_key`, or under `AITOS_HOME`.
`aitos setup` prints each provider and that path. It does not print the key.

Compose settings for the API live in `docker-compose.config.yml`, which `docker-compose.yml` includes.
The `cli` service does not receive those variables. Put them in `aitos.env` for the CLI.

Ollama Cloud sign-in, with the stack already running:

```bash
scripts/container.sh exec ollama ollama signin
```

`uv run poe ollama-signin` is the same command. The sign-in is stored in the `ollama_data` volume.

## Stop

```bash
COMPOSE_FILE=docker-compose.yml scripts/container.sh stop tika ollama
```
