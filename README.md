# AiToS

## Introduction

AiToS is a full-stack web application and CLI tool that analyzes resumes against job descriptions using local AI models via Ollama,
simulating Applicant Tracking System (ATS) behavior to help job seekers understand how their resume may be scored.

## Features

- Upload and analyze resumes (PDF, DOCX) against job descriptions
- ATS-style scoring: keyword match, parsing clarity, formatting safety
- Manage CVs, job descriptions, and analysis reports through a web interface
- Standalone CLI tools for quick analysis and tailored CV generation
- Fully containerized — bring your own Ollama models

## Quick Start

### Web Application

Build and start the production stack:

```bash
docker compose -f docker-compose.dev.yaml -f docker-compose.prod.yaml up --build -d
```

`docker-compose.dev.yaml` defines the services.
`docker-compose.prod.yaml` serves the UI with nginx.

- UI: <http://localhost:8080>
- API and Swagger UI: <http://localhost:3000>

Docker pulls the images.
Node.js, Python, and Ollama run in those containers.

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

Development setup, the API, and the web UI are covered in [README.dev.md](README.dev.md).

## License

[MIT License](LICENSE)

---

## A Note From the Author

Hi there! 👋 AiToS started as a weekend experiment: a shell script that grew into a web application for trying resume analysis with local models.

The app runs on Linux and macOS. Windows users can try it with Docker Compose through WSL.

### For users

- The scores and suggestions are here for you to experiment with and learn from.
- Please review anything you plan to send. A result can miss context or get a detail wrong.
- AiToS is a way to explore how a resume might be read. It is not career advice, and how you use it is up to you.

### For developers

- What you see here is a working project, shared so you can read it and build on it.
- Forks are welcome. Adapt it at your own pace and in your own direction.
