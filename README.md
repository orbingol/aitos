# AiToS

## Introduction

AiToS is a full-stack web application and CLI tool that analyzes resumes against job descriptions.
It is local-first, with optional cloud providers, and simulates Applicant Tracking System (ATS) behavior to help job seekers understand how their resume may be scored.

## Features

- Upload and analyze resumes (PDF, DOCX) against job descriptions
- ATS-style scoring: keyword match, parsing clarity, formatting safety
- Manage CVs, job descriptions, and analysis reports through a web interface
- The `aitos` CLI for quick analysis and tailored CV generation
- Fully containerized — bring your own Ollama models

## Quick Start

Install Docker with the Compose plugin (or Apple Container with
[opossum](https://suruseas.github.io/opossum/)), then open a terminal in this
repository.

### CLI

Point `AITOS_CLI_DATA` at the folder that holds your resume and job files.
Paths passed to `analyze` are relative to that folder (mounted at `/data`).

#### Fully containerized

Compose runs Tika and Ollama. Pull a model once, then analyze:

```bash
docker compose --profile init run --rm ollama-init
AITOS_CLI_DATA=./my-files docker compose --profile tools run --rm cli \
  analyze my_cv.docx job_desc.txt
```

A smaller first pull:

```bash
OLLAMA_INIT_MODELS="gemma4:e4b" docker compose --profile init run --rm ollama-init
```

#### Container Tika + host Ollama

Use Ollama on your machine (including MLX on Apple Silicon) and keep Tika in
Compose. Append `docker-compose.host-ollama.yml` so Compose Ollama stays off
and the CLI defaults to `http://host.docker.internal:11434`.

```bash
# Host: install Ollama, then pull a model (MLX example on Apple Silicon)
ollama pull gemma4:e4b-mlx

AITOS_OLLAMA_MLX=true \
  AITOS_CLI_DATA=./my-files \
  docker compose -f docker-compose.yml -f docker-compose.host-ollama.yml \
  --profile tools run --rm cli \
  analyze my_cv.docx job_desc.txt --model gemma4:e4b-mlx
```

Omit `AITOS_OLLAMA_MLX` when the host daemon is plain Linux Ollama.
On Apple Container / opossum, `scripts/container.sh` with `AITOS_HOST_OLLAMA=1`
fills `AITOS_OLLAMA_URL` from the Compose network gateway when unset (opossum
does not honor `host.docker.internal`).

#### Host CLI + containers

Install the `aitos` wheel (see the documentation), run Tika and optionally
Ollama in Compose, and point the host CLI at them:

```bash
docker compose up -d tika ollama
# aitos.env / environment, for example:
#   TIKA_URL=http://localhost:9998
#   OLLAMA_URL=http://localhost:11434
aitos analyze ./my_cv.docx ./job_desc.txt
```

With host Ollama only, start Tika and set `OLLAMA_URL` to your local daemon
(`http://localhost:11434`).

### Web UI

Make sure port 8080 is free before you start.

```bash
docker compose up --build -d
docker compose --profile init run --rm ollama-init
```

When that finishes, open <http://localhost:8080>.
The API reference is at <http://localhost:8080/api/docs>, and the documentation is at `/docs`.
Those are the only addresses this stack opens.

The model pull might be large, and the download might take a while.
A smaller model is enough if you just want to try the app:

```bash
OLLAMA_INIT_MODELS="gemma4:e4b" docker compose --profile init run --rm ollama-init
```

To use Ollama on the host instead of the Compose service:

```bash
AITOS_OLLAMA_MLX=true docker compose -f docker-compose.yml \
  -f docker-compose.host-ollama.yml up --build -d
```

Pull models with `ollama pull` on the host. Compose still runs Tika, the API,
and the UI on port 8080.

When you are done, `docker compose down` stops the stack.
`docker compose down -v` also deletes saved resumes, reports, and models, so use it when you want to start fresh.

See the documentation for flags, exit codes, and configuration directives.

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
