# AiToS

## Introduction

AiToS is a full-stack web application and CLI tool that analyzes resumes against job descriptions using local AI models via Ollama,
simulating Applicant Tracking System (ATS) behavior to help job seekers understand how their resume may be scored.

![Dashboard](/docs/assets/aitos-dashboard.png?raw=true "AiToS Dashboard")

## Features

- Upload and analyze resumes (PDF, DOCX) against job descriptions
- ATS-style scoring: keyword match, parsing clarity, formatting safety
- Manage CVs, job descriptions, and analysis reports through a web interface
- Standalone CLI tools for quick analysis and tailored CV generation
- Fully containerized — bring your own Ollama models

## Quick Start

### Web Application

```bash
scripts/container.sh up --build
```

`scripts/container.sh` uses Docker Compose when it is available, and opossum otherwise. `AITOS_COMPOSE_RUNTIME=docker` or `AITOS_COMPOSE_RUNTIME=opossum` selects one.

- Frontend: <http://localhost:3001>
- Backend API and Swagger UI: <http://localhost:3000>

Docker pulls all required services. No local Node.js, Python, or Ollama installation needed.

If this checkout previously ran the Node backend, remove the old volumes once so they do not shadow the new images:

```bash
scripts/container.sh down -v
```

That removes `frontend_node_modules` as well as the leftover `backend_node_modules`, `backend_db`, and `backend_uploads` volumes.

### CLI Tools

See [cli/README.md](cli/README.md) for more details.

To run only CLI dependencies (Tika + Ollama), use:

```bash
docker compose -f docker-compose.cli.yml up -d
```

To pre-pull model(s) first:

```bash
OLLAMA_INIT_MODELS="gemma4:31b" docker compose -f docker-compose.cli.yml --profile init up ollama-init
```

To reuse models from a local Ollama install, mount the local model directory:

```bash
OLLAMA_MODELS_PATH="$HOME/.ollama" docker compose -f docker-compose.cli.yml up -d
```

Then pass `--tika-url` and `--ollama-url` to the CLI scripts.

### Extended Documentation

For the full feature breakdown, API reference, scoring details, local development setup, and deployment options see [README.dev.md](README.dev.md).

## License

[MIT License](LICENSE)

---

## A Note From the Author

Hi there! 👋 AiToS started as a weekend experiment: a shell script that grew into a web application for trying resume analysis with local models.

The app runs on Linux and macOS. Windows users can try it with Docker Compose through WSL.

⚠️ **Important:** This project is not under active development. I am leaving it in its current form, and I hope you find it useful.
Building it with Tailwind CSS and Ollama's API was a pleasure.

### For users

- The scores and suggestions are here for you to experiment with and learn from.
- Please review anything you plan to send. A result can miss context or get a detail wrong.
- AiToS is a way to explore how a resume might be read. It is not career advice, and how you use it is up to you.

### For developers

- What you see here is a working project, shared so you can read it and build on it.
- Forks are welcome. Adapt it at your own pace and in your own direction.
