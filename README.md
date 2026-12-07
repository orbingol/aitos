# AiToS

## Introduction

AiToS is a full-stack web application and CLI tool that analyzes resumes against job descriptions using local AI models via Ollama,
simulating Applicant Tracking System (ATS) behavior to help job seekers understand how their resume may be scored.

<figure>
  <img src="docs/_static/aitos-ui.png" alt="The AiToS dashboard">
  <figcaption>AiToS web app UI</figcaption>
</figure>

## Features

- Upload and analyze resumes (PDF, DOCX) against job descriptions
- ATS-style scoring: keyword match, parsing clarity, formatting safety
- Manage CVs, job descriptions, and analysis reports through a web interface
- The `aitos` CLI for quick analysis and tailored CV generation
- Fully containerized — bring your own Ollama models

## Quick Start

Install Docker with the Compose plugin, then open a terminal in this repository.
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

To score a resume from the terminal, point `AITOS_CLI_DATA` at the folder that holds your files:

```bash
AITOS_CLI_DATA=./my-files docker compose run --rm cli analyze my_cv.docx job_desc.txt
```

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
