---
name: app-start-cli-services
description: >-
  Starts Tika and Ollama and runs the aitos CLI in the cli compose service, including the model prefetch.
  Use when running aitos analyze or aitos build, or when pulling models for the CLI.
---

# CLI services

From the repository root. Use `scripts/container.sh`. Leave the wheel off the host.

The `cli` service is profile `tools` in `docker-compose.yml`. Entrypoint is `aitos`. Working directory is `/data`.
The volume is `${AITOS_CLI_DATA:-./.examples/data}`.
It sets `TIKA_URL` to `http://tika:9998` and `OLLAMA_URL` from `AITOS_OLLAMA_URL` (default `http://ollama:11434`).
It depends on Tika (healthy) and Ollama (started). It publishes no ports.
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

`AITOS_CLI_DATA` is the host directory mounted at `/data`. The default is `./.examples/data`.
Samples in that directory include `cv1.docx` and `job2.txt`.

Runtime image:

```bash
AITOS_CLI_DATA=./.examples/data COMPOSE_PROFILES=tools scripts/container.sh run --rm cli analyze cv1.docx job2.txt
```

```bash
COMPOSE_PROFILES=tools scripts/container.sh run --rm cli build . job2.txt
```

Working tree:

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml COMPOSE_PROFILES=tools scripts/container.sh run --rm cli analyze cv1.docx job2.txt
```

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml COMPOSE_PROFILES=tools scripts/container.sh run --rm cli build . job2.txt
```

`run` starts Tika and Ollama when they are not already up.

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

## Stop

```bash
COMPOSE_FILE=docker-compose.yml scripts/container.sh stop tika ollama
```
