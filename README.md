# AiToS

## Introduction

AiToS is a full-stack web application and CLI tool that analyzes resumes against job descriptions using local AI models via Ollama,
simulating Applicant Tracking System (ATS) behavior to help job seekers understand how their resume may be scored.

## Features

- Upload and analyze resumes (PDF, DOCX) against job descriptions
- ATS-style scoring: keyword match, parsing clarity, formatting safety
- Manage CVs, job descriptions, and analysis reports through a web interface
- The `aitos` CLI for quick analysis and tailored CV generation (`pip`/`uv tool install` from GitHub Releases)
- Fully containerized — bring your own Ollama models

## Quick Start

### Web Application

Build and start the production stack:

```bash
docker compose up --build -d
```

`COMPOSE_FILE=docker-compose.yml scripts/container.sh up --build` starts the same stack.

Everything is served on <http://localhost:8080>: the UI, the API under `/api`, and Swagger UI at <http://localhost:8080/api/docs>. No other port is published.

Docker pulls the images.
Node.js 26 LTS, Python 3.12, and Ollama run in those containers.

## CLI

End users install the wheel from GitHub Releases.
In this repository, use the `cli` service. Do not install the wheel on the host.

### Install

Python 3.12 or newer.
For version `<v>`, the wheel URL is `https://github.com/orbingol/aitos/releases/download/v<v>/aitos-<v>-py3-none-any.whl`.
A tag `v1.2.3` uses `1.2.3` in the file name.

```bash
uv tool install https://github.com/orbingol/aitos/releases/download/v<v>/aitos-<v>-py3-none-any.whl
```

```bash
pipx install https://github.com/orbingol/aitos/releases/download/v<v>/aitos-<v>-py3-none-any.whl
```

### Setup

`aitos setup` checks Ollama and Tika, offers to write the user env file, and prints install commands for anything missing.
It pulls prompt models only after confirmation. `--yes` accepts those prompts.
`--check` changes nothing and exits 1 when Ollama is unreachable.
`--model` may be repeated and limits which models are pulled.

Config is `$AITOS_HOME/config`, then `$XDG_CONFIG_HOME/aitos`, then `~/.config/aitos`.
Data is `$AITOS_HOME/data`, then `$XDG_DATA_HOME/aitos`, then `~/.local/share/aitos`.
The user env file is `aitos.env` in that config directory.

When Ollama is down, setup names Ollama.app, `brew install ollama`, the Linux install at <https://ollama.com/download/linux>, and:

```bash
docker run -d -p 11434:11434 -v ollama:/root/.ollama ollama/ollama
```

Tika is optional. `--extractor auto` uses the local reader when Tika does not answer.
When Tika is down, setup prints:

```bash
docker run -d -p 9998:9998 apache/tika:latest-full
```

### Usage

```bash
aitos analyze RESUME JOB
aitos build DATA_DIR TARGET_JOB
aitos setup
aitos serve
aitos --version
```

`analyze` compares one resume with one job description.
`build` reads numbered `cvN` and `jobN` pairs and writes a tailored CV for the target job.
`serve` starts the API. Without the `[server]` extra it prints `Install aitos[server] to run the API.` and exits 1.
The API image runs `aitos serve`. The wheel does not include the server extra.
`--version` prints the installed version.

`analyze` flags: `--prompt`, `--model`, `--text-only`, `--extractor`, `--poppler`, `--tika-url`, `--ollama-url`.
`build` flags: `--story`, `--prompt`, `--model`, `--output`, `--extractor`, `--poppler`, `--tika-url`, `--ollama-url`.
`setup` flags: `--check`, `--yes`, `--model`.
`serve` flags: `--host` (default `0.0.0.0`), `--port` (default `3000`), `--reload`.

`--extractor` is `auto` (the default), `tika`, or `local`.
`auto` uses Tika when it answers, and the local reader otherwise.
`--poppler` selects `--extractor local`.
`--text-only` prints the human-readable report. The default prints the JSON payload, then that report.
`--output` defaults to `./cv_output_<YYYY-mm-dd_HH-MM-SS>.txt`.
Default prompts are `cv-analyzer-default.yaml` for analyze and `cv-builder-default.yaml` for build.

Exit codes are 0 on success, 1 when a command fails (the message goes to stderr), and 2 on a usage error.

### Container

The `cli` service (profile `tools`) uses entrypoint `aitos` and working directory `/data`.
It mounts `${AITOS_CLI_DATA:-./.examples/data}` at `/data`.
Tika and Ollama are reached on the Compose network, so the service publishes no ports.
Production still publishes only port 8080.

Runtime image (no `COMPOSE_FILE`):

```bash
AITOS_CLI_DATA=./.examples/data COMPOSE_PROFILES=tools scripts/container.sh run --rm cli analyze cv1.docx job2.txt
```

```bash
COMPOSE_PROFILES=tools scripts/container.sh run --rm cli build . job2.txt
```

Dev tree (`aitos-backend:dev`, with `./src` mounted):

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml COMPOSE_PROFILES=tools scripts/container.sh run --rm cli analyze cv1.docx job2.txt
```

`ollama-init` (profile `init`) pulls the models in `OLLAMA_INIT_MODELS`.
When that variable is unset, the service pulls `gemma4:31b`.

```bash
COMPOSE_PROFILES=init OLLAMA_INIT_MODELS="gemma4:31b" scripts/container.sh up ollama-init
```

The base `ollama` service mounts `${OLLAMA_MODELS_PATH:-ollama_data}` at `/root/.ollama`.
Set `OLLAMA_MODELS_PATH` to reuse a local model directory.

Apache Tika contains Bouncy Castle cryptography (ECCN 5D002). See <https://github.com/apache/tika/blob/main/README.md>.
AiToS pulls the official image and does not ship Tika.

## Good to Know

### For users

- The scores and suggestions are here for you to experiment with and learn from.
- Please review anything you plan to send. A result can miss context or get a detail wrong.
- AiToS is a way to explore how a resume might be read. It is not career advice, and how you use it is up to you.

### For developers

- What you see here is a working project, shared so you can read it and build on it.
- Forks are welcome. Adapt it at your own pace and in your own direction.

## License

[MIT](LICENSE)
