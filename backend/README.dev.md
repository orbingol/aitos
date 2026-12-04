# AiToS Backend - Development

Python 3.14, FastAPI, and SQLite.
Layout, configuration, and regenerating Pydantic models from `openapi.yaml` are in [README.md](README.md).
This file lists the HTTP API and the scores an analysis returns.

The published contract is [openapi.yaml](openapi.yaml) (OpenAPI 3.2.0).
Swagger UI is served from that file at <http://localhost:3000/> when the backend is running.
FastAPI's own schema is not served.

Commands below run from the repository root.

## CVs

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/cv` | Upload a CV (`multipart/form-data`) |
| `GET` | `/api/cv` | List CVs, newest first, with text previews |
| `GET` | `/api/cv/{id}` | CV details and the full extracted text |
| `PUT` | `/api/cv/{id}` | Replace the extracted text |
| `DELETE` | `/api/cv/{id}` | Delete a CV |

## Job descriptions

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/jd` | Create a job description |
| `GET` | `/api/jd` | List job descriptions with previews |
| `GET` | `/api/jd/{id}` | Job description details |
| `PUT` | `/api/jd/{id}` | Update the title and text |
| `DELETE` | `/api/jd/{id}` | Delete a job description |

## Analysis and reports

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/analyze` | Analyze a CV against a job description with a chosen model |
| `GET` | `/api/report` | List analysis reports |
| `GET` | `/api/report/{id}` | Report with scores, the human-readable write-up, and the source texts |
| `POST` | `/api/report/{id}/reanalyze` | Run the analysis again with a different model |
| `DELETE` | `/api/report/{id}` | Delete a report |

## Models

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Database, Tika, and Ollama reachability |
| `GET` | `/api/ollama/tags` | Models installed in Ollama |
| `GET` | `/api/ollama/recommended-models` | Suggestions from `prompts/recommended-models.yaml`. With `OLLAMA_MLX=true`, the `apple` alternative replaces `name` |
| `POST` | `/api/ollama/pull` | Pull a model into Ollama |
| `DELETE` | `/api/ollama/delete` | Remove a model from Ollama |

## Scoring

Each analysis asks the model for five scores from 0 to 100, plus a short qualitative report.
The weights are written in [prompts/cv-analyzer-default.yaml](../prompts/cv-analyzer-default.yaml).

| Score | Description |
|---|---|
| `parsing_clarity_score` | How completely an ATS can parse the resume |
| `keyword_match_score` | Alignment between the resume and the job description |
| `formatting_safety_score` | Absence of ATS-hostile formatting (tables, columns, graphics) |
| `overall_score` | The model's own holistic assessment |
| `weighted_overall_score` | `0.4 × keyword_match + 0.3 × parsing_clarity + 0.3 × formatting_safety` |

Qualitative fields:

- **Top missing keywords** — terms in the job description that are absent from the resume
- **Technical questions** — job-specific questions the candidate could expect or ask
- **Cultural questions** — culture and values questions drawn from the job description
- **Summary** — one or two sentences

## Tests

Unit tests use an in-process app and do not need Tika or Ollama:

```bash
scripts/container.sh run --rm backend uv run pytest -m "not integration"
```

Integration tests call Tika and Ollama. `./run-tests.sh` starts that stack. Against a stack that is already running:

```bash
scripts/container.sh exec backend uv run pytest -m integration
```

`tests/unit/test_openapi_spec.py` and `tests/unit/test_openapi_contract.py` check the contract. Run them after regenerating models, as described in [README.md](README.md).
