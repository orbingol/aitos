"""Analysis against the running Ollama and OpenAI-compatible services."""

import os
from pathlib import Path

import httpx
import pytest

from tests._fixtures.pdf import build_resume_pdf

pytestmark = pytest.mark.integration


@pytest.mark.asyncio
async def test_analyze_returns_a_report_id(client: httpx.AsyncClient) -> None:
    uploaded = await client.post(
        "/api/cv",
        files={"file": ("resume.pdf", build_resume_pdf(), "application/pdf")},
    )
    assert uploaded.status_code == 200, uploaded.text
    created = await client.post(
        "/api/jd",
        json={"title": "Software Engineer", "text": "React, Node.js, and Kubernetes experience required."},
    )
    assert created.status_code == 200, created.text
    analyzed = await client.post(
        "/api/analyze",
        json={"cvId": uploaded.json()["id"], "jdId": created.json()["id"], "model": "gemma3"},
    )
    assert analyzed.status_code == 200, analyzed.text
    assert "reportId" in analyzed.json()


@pytest.mark.asyncio
async def test_openai_compatible_analysis_stores_the_provider(client: httpx.AsyncClient) -> None:
    if not os.environ.get("OPENAI_COMPAT_URL", "").strip():
        pytest.skip("OPENAI_COMPAT_URL is unset")
    uploaded = await client.post(
        "/api/cv",
        files={"file": ("resume.pdf", build_resume_pdf(), "application/pdf")},
    )
    assert uploaded.status_code == 200, uploaded.text
    created = await client.post(
        "/api/jd",
        json={"title": "Software Engineer", "text": "React, Node.js, and Kubernetes experience required."},
    )
    assert created.status_code == 200, created.text
    analyzed = await client.post(
        "/api/analyze",
        json={
            "cvId": uploaded.json()["id"],
            "jdId": created.json()["id"],
            "model": "mock-compat",
            "provider": "openai-compatible",
        },
    )
    assert analyzed.status_code == 200, analyzed.text
    detail = await client.get(f"/api/report/{analyzed.json()['reportId']}")
    assert detail.status_code == 200, detail.text
    body = detail.json()
    assert body["provider"] == "openai-compatible"
    assert body["model"] == "mock-compat"
    assert body["jsonReport"]["overall_score"] == 85
    assert "the resume is readable" in body["humanReport"]
    key_path = os.environ.get("OPENAI_COMPAT_API_KEY_FILE", "").strip()
    if key_path and Path(key_path).is_file():
        secret = Path(key_path).read_text(encoding="utf-8").strip()
        assert secret
        assert secret not in detail.text
