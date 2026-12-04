---
name: app-start-cli-services
description: >-
  Starts Apache Tika and Ollama for the CLI tools, including the optional model prefetch.
  Use when running aitos-analyzer.sh or aitos-builder.sh, or when pulling models for those scripts.
---

# CLI services

From the repository root. These commands use `docker-compose.cli.yml` only. `scripts/container.sh` always loads the main Compose file, so call the runtime directly.

`docker-compose.cli.yml` is unchanged by the Python backend. It starts Tika on port 9998 and Ollama on port 11434.

## Start

Docker Compose:

```bash
docker compose -f docker-compose.cli.yml up -d
```

opossum:

```bash
opossum -f docker-compose.cli.yml up
```

Pass `--tika-url http://localhost:9998` and `--ollama-url http://localhost:11434` to the scripts in `cli/`.

## Prefetch models

The `ollama-init` service is behind the `init` profile. Replace the model list as needed.

```bash
OLLAMA_INIT_MODELS="gemma4:31b" docker compose -f docker-compose.cli.yml --profile init up ollama-init
```

```bash
OLLAMA_INIT_MODELS="gemma4:31b" opossum -f docker-compose.cli.yml --profile init up ollama-init
```

## Reuse a local model store

```bash
OLLAMA_MODELS_PATH="$HOME/.ollama" docker compose -f docker-compose.cli.yml up -d
```

The same variable works with opossum. The container and a host Ollama then share that directory.

## Stop

```bash
docker compose -f docker-compose.cli.yml down
```

```bash
opossum -f docker-compose.cli.yml down
```
