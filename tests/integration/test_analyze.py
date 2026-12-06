"""Analysis against the running Ollama service."""

import httpx
import pytest

from tests.pdf_fixture import build_resume_pdf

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
