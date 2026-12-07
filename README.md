# AiToS

## Introduction

AiToS is a full-stack web application and CLI tool that analyzes resumes against job descriptions using local AI models via Ollama,
simulating Applicant Tracking System (ATS) behavior to help job seekers understand how their resume may be scored.

## Features

- Upload and analyze resumes (PDF, DOCX) against job descriptions
- ATS-style scoring: keyword match, parsing clarity, formatting safety
- Manage CVs, job descriptions, and analysis reports through a web interface
- The `aitos` CLI for quick analysis and tailored CV generation
- Fully containerized — bring your own Ollama models

## Quick Start

Install Docker with the Compose plugin, and open a terminal in this repository.
Make sure port 8080 is free.

```bash
docker compose up --build -d
docker compose --profile init run --rm ollama-init
```

Open <http://localhost:8080>.
The API and Swagger UI are under `/api`.
The guide is at <http://localhost:8080/docs/>.
Nothing else is published.

The model pull is large.
A smaller tag is enough to try the app:

```bash
OLLAMA_INIT_MODELS="gemma4:e4b" docker compose --profile init run --rm ollama-init
```

Score a resume. Point `AITOS_CLI_DATA` at the folder that holds the files:

```bash
AITOS_CLI_DATA=./my-files docker compose run --rm cli analyze my_cv.docx job_desc.txt
```

Stop the stack with `docker compose down`.
`docker compose down -v` also deletes saved resumes, reports, and models.

CLI details are in [README.project.md](README.project.md).
Flags, setup, and how a run is stored are in the guide.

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
