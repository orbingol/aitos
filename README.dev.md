# AiToS - Technical Reference

This document covers the full feature set, API reference, scoring system, deployment options, local development
setup, and testing. For a quick overview see [README.md](README.md).

## Table of Contents

- [Features](#features)
- [Project Structure](#project-structure)
- [Local Development](#local-development)
- [Docker Deployment](#docker-deployment)
- [API Reference](#api-reference)
- [Scoring System](#scoring-system)
- [Testing](#testing)

---

## Features

### Backend (Python 3.14 + FastAPI + SQLite)

- Upload and parse resumes in PDF and DOCX format via Apache Tika
- Create and manage job descriptions
- AI-powered ATS analysis using Ollama models
- Comprehensive scoring: keyword matching, formatting safety, parsing clarity
- REST API described by OpenAPI 3.2.0, with Swagger UI served from that file
- Full CRUD for CVs, job descriptions, and reports

### Frontend (React + Vite)

- Responsive web interface built with Tailwind CSS
- Drag-and-drop file upload for CVs
- Job description management
- Analysis results with detailed per-metric scoring
- Report management and side-by-side comparison
- Model selection and management

### CLI Tools

- `aitos-analyzer.sh` — standalone analysis against a job description; outputs a JSON report and a human-readable summary
- `aitos-builder.sh` — generates a tailored CV in plain text from example CV/job pairs and a target job description
- Both tools accept PDF, DOCX, and plain text; PDF extraction uses Apache Tika by default with Poppler as an alternative
- Driven by YAML prompt files — swap models or customise prompts without touching the scripts

See [cli/README.md](cli/README.md) for full CLI documentation.

---

## Project Structure

```text
aitos/
├── backend/
│   ├── src/aitos/           # FastAPI app, services, gateways, database
│   ├── migrations/          # Alembic revisions
│   ├── openapi.yaml         # Published OpenAPI 3.2.0 contract
│   ├── tests/               # pytest unit, contract, and integration tests
│   └── docker/              # Backend image and entrypoint
├── frontend/
│   ├── src/                 # React components and the API client
│   ├── package.json         # Standalone Yarn 4 project
│   ├── yarn.lock
│   └── docker/              # Frontend image
├── prompts/                 # YAML prompt templates shared by the backend and the CLI
├── cli/                     # Analyzer and builder scripts
├── scripts/container.sh     # Docker Compose or opossum
├── docker-compose.yml
└── docker-compose.test.yml
```

---

## Local Development

Nothing is installed on the host. `scripts/container.sh` uses Docker Compose when `docker compose version` succeeds,
and [opossum](https://suruseas.github.io/opossum/) otherwise.
`AITOS_COMPOSE_RUNTIME=docker` or `AITOS_COMPOSE_RUNTIME=opossum` forces one.

```bash
scripts/container.sh up --build
scripts/container.sh logs
scripts/container.sh down
```

- Frontend: <http://localhost:3001>
- Backend and Swagger UI: <http://localhost:3000>
- Ollama: <http://localhost:11434>
- Tika: <http://localhost:9998>

The backend entrypoint creates the SQLite database and runs `alembic upgrade head`.
Source, the repository `prompts/` directory, migrations, and `openapi.yaml` are bind-mounted, and uvicorn reloads.
A prompt edit is picked up from that mount, so the backend image does not need a rebuild.

After this repository switched off the Node backend, run `scripts/container.sh down -v` once.
That drops the leftover `backend_node_modules`, `backend_db`, and `backend_uploads` volumes and the
`frontend_node_modules` volume, which would otherwise hide the frontend image's `yarn install`.

### Commands

| Command | What it does |
|---|---|
| `scripts/container.sh up --build` | Build and start the stack |
| `scripts/container.sh logs` | Tail service logs |
| `scripts/container.sh down` | Stop and remove containers |
| `scripts/container.sh run --rm backend uv run pytest -m "not integration"` | Backend unit tests |
| `./run-tests.sh` | Full stack with mock Ollama, then backend and frontend coverage |
| `COMPOSE_PROFILES=tools scripts/container.sh run --rm lint` | pre-commit (ruff, ESLint, markdownlint) |
| `COMPOSE_PROFILES=tools scripts/container.sh run --rm lint sh -c 'cd /app/frontend && corepack yarn up'` | Update frontend dependencies inside the lint image |

---

## Docker Deployment

The recommended way to run AiToS. All services — backend, frontend, Ollama, and Apache Tika — are included.

```bash
scripts/container.sh up --build
scripts/container.sh logs
scripts/container.sh down -v
```

Services and their defaults:

| Service | URL |
|---|---|
| Frontend | <http://localhost:3001> |
| Backend API | <http://localhost:3000> |
| Ollama | <http://localhost:11434> |

Services communicate over Docker's internal network using their service names.

To use Ollama installed on the host, including MLX tags on Apple Silicon:

```bash
AITOS_OLLAMA_URL=http://host.docker.internal:11434 AITOS_OLLAMA_MLX=true scripts/container.sh up
```

`AITOS_OLLAMA_MLX` defaults to false. Leave it false when Ollama runs in the Linux container.
With it set, the `apple` tag in each entry's `alt` list is suggested in place of `name`.

---

## API Reference

Full OpenAPI specification: `backend/openapi.yaml`
Interactive Swagger UI: <http://localhost:3000> (when the backend is running)

### CV Management

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/cv` | Upload a CV (`multipart/form-data`) |
| `GET` | `/api/cv` | List all CVs with text previews |
| `GET` | `/api/cv/:id` | Get CV details and full extracted text |
| `PUT` | `/api/cv/:id` | Update CV content |
| `DELETE` | `/api/cv/:id` | Delete a CV |

### Job Description Management

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/jd` | Create a job description |
| `GET` | `/api/jd` | List all job descriptions with previews |
| `GET` | `/api/jd/:id` | Get job description details |
| `PUT` | `/api/jd/:id` | Update job description content |
| `DELETE` | `/api/jd/:id` | Delete a job description |

### Analysis & Reports

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/analyze` | Analyze a CV against a JD with a specified model |
| `GET` | `/api/report` | List all analysis reports |
| `GET` | `/api/report/:id` | Get a detailed report with all scores |
| `POST` | `/api/report/:id/reanalyze` | Re-run analysis with a different model |
| `DELETE` | `/api/report/:id` | Delete a report |

### Model Management

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/ollama/tags` | List available Ollama models |
| `GET` | `/health` | Database, Tika, and Ollama reachability |
| `GET` | `/api/ollama/recommended-models` | Models suggested by `prompts/recommended-models.yaml`. With `OLLAMA_MLX=true`, the `apple` alternative replaces `name` |
| `POST` | `/api/ollama/pull` | Pull a model into Ollama |
| `DELETE` | `/api/ollama/delete` | Remove a model from Ollama |

---

## Scoring System

Each analysis produces five numeric scores (0–100) and a set of qualitative outputs.

| Score | Description |
|---|---|
| `parsing_clarity_score` | How completely an ATS can parse the resume |
| `keyword_match_score` | Alignment between resume content and job description requirements |
| `formatting_safety_score` | Absence of ATS-hostile formatting (tables, columns, graphics) |
| `overall_score` | Model's own holistic assessment |
| `weighted_overall_score` | `0.4 × keyword_match + 0.3 × parsing_clarity + 0.3 × formatting_safety` |

Qualitative outputs:

- **Top missing keywords** — terms present in the JD but absent from the resume
- **Technical questions** — job-specific interview questions the candidate could expect or ask
- **Cultural questions** — culture and values questions based on the JD
- **Summary** — one or two sentence overall assessment

---

## Testing

### Full stack (recommended for CI)

Combines the main Compose file with a test override that substitutes a mock Ollama service, waits for health
endpoints, runs coverage inside the containers, then tears everything down:

```bash
./run-tests.sh
```

### Backend only (pytest)

```bash
scripts/container.sh run --rm backend uv run pytest -m "not integration"
scripts/container.sh run --rm backend uv run pytest -m integration
```

Integration tests expect the Tika and Ollama services from the Compose stack. `./run-tests.sh` is the path that provides them.

### Frontend only (Vitest)

```bash
scripts/container.sh run --rm frontend yarn test
scripts/container.sh run --rm frontend yarn test:coverage
```

Uses `jsdom` as the test environment. Coverage is collected via V8 and written as text, JSON, and HTML.

### CI

GitHub Actions runs the web app workflow on pushes and pull requests that touch the backend, frontend, Compose files, or `run-tests.sh`. See `.github/workflows/tests-app.yml`.
