"""Production compose smoke: SPA, Swagger, docs, and one analysis.

``scripts/run-tests.sh`` starts an isolated smoke Compose project
(``aitos-smoke`` / ``aitos-smoke-<worktree>``) with
``docker-compose.yml:docker-compose.test.yml`` so Ollama and the OpenAI
gateway are the test mocks, then sets ``AITOS_SMOKE_BASE_URL`` to the
production nginx frontend on that network (``http://frontend:8080``).
"""

from __future__ import annotations

import pytest

from tests._fixtures.pdf import build_resume_pdf
from tests._fixtures.texts import JOB_TEXT
from tests._helpers.http import ANALYZE, CV, DOCS, JD, REPORT
from tests.system.support import http_json, http_text

pytestmark = pytest.mark.system


def test_production_root_serves_spa(smoke_base_url: str) -> None:
    """GET ``/`` returns the static app shell."""
    status, body = http_text(smoke_base_url, "/")
    assert status == 200, body
    assert "<html" in body.lower()
    assert len(body) > 50


def test_production_api_docs(smoke_base_url: str) -> None:
    """GET ``/api/docs`` serves Swagger UI through nginx."""
    status, body = http_text(smoke_base_url, DOCS)
    assert status == 200, body
    lowered = body.lower()
    assert "swagger" in lowered or "openapi" in lowered or "aitos" in lowered


def test_production_guide_docs(smoke_base_url: str) -> None:
    """GET ``/docs/`` serves the Sphinx guide through nginx."""
    status, body = http_text(smoke_base_url, "/docs/")
    assert status == 200, body
    lowered = body.lower()
    assert "aitos" in lowered or "documentation" in lowered or "toctree" in lowered or "<html" in lowered


def test_production_one_analysis(smoke_base_url: str) -> None:
    """Upload, analyze, and read a report through the production frontend proxy."""
    status, uploaded, text = http_json(
        smoke_base_url,
        "POST",
        CV,
        files={"file": ("resume.pdf", build_resume_pdf("Smoke resume"), "application/pdf")},
        timeout_s=120,
    )
    assert status == 200, text
    assert isinstance(uploaded, dict)

    status, created, text = http_json(
        smoke_base_url,
        "POST",
        JD,
        body={"title": "Smoke Engineer", "text": JOB_TEXT},
        timeout_s=60,
    )
    assert status == 200, text
    assert isinstance(created, dict)

    status, analyzed, text = http_json(
        smoke_base_url,
        "POST",
        ANALYZE,
        body={"cvId": uploaded["id"], "jdId": created["id"], "model": "gemma3"},
        timeout_s=120,
    )
    assert status == 200, text
    assert isinstance(analyzed, dict)
    report_id = analyzed["reportId"]

    status, detail, text = http_json(smoke_base_url, "GET", f"{REPORT}/{report_id}", timeout_s=60)
    assert status == 200, text
    assert isinstance(detail, dict)
    assert detail["jsonReport"]["overall_score"] == 85
    assert detail["provider"] == "ollama"
