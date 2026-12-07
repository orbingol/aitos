"""HTTP routes against the in-process app and the fake Ollama gateway."""

from pathlib import Path

import httpx
import pytest
import respx

from tests.fakes import FakeOllamaGateway
from tests.pdf_fixture import build_resume_pdf

pytestmark = pytest.mark.unit


@pytest.mark.asyncio
async def test_health_reports_every_dependency(client: httpx.AsyncClient) -> None:
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"database": True, "tika": True, "ollama": True}


@pytest.mark.asyncio
async def test_cv_upload_list_update_and_delete(client: httpx.AsyncClient, tmp_path: Path) -> None:
    empty = await client.get("/api/cv")
    assert empty.status_code == 200
    assert empty.json() == []

    missing = await client.post("/api/cv")
    assert missing.status_code == 400
    assert "error" in missing.json()

    uploaded = await client.post(
        "/api/cv",
        files={"file": ("resume.pdf", build_resume_pdf(), "application/pdf")},
    )
    assert uploaded.status_code == 200
    body = uploaded.json()
    assert body["filename"] == "resume.pdf"
    assert body["preview"] == "Extracted resume text"
    cv_id = body["id"]

    detail = await client.get(f"/api/cv/{cv_id}")
    assert detail.status_code == 200
    assert detail.json()["text"] == "Extracted resume text"
    assert detail.json()["content"] == "Extracted resume text"

    updated = await client.put(f"/api/cv/{cv_id}", json={"content": "Edited resume"})
    assert updated.status_code == 200
    assert updated.json() == {"ok": True}
    assert (await client.get(f"/api/cv/{cv_id}")).json()["text"] == "Edited resume"

    listed = await client.get("/api/cv/")
    assert listed.status_code == 200
    assert listed.json()[0]["preview"] == "Edited resume"

    deleted = await client.delete(f"/api/cv/{cv_id}")
    assert deleted.status_code == 200
    assert (await client.get(f"/api/cv/{cv_id}")).status_code == 404
    assert list((tmp_path / "uploads").iterdir()) == []


@pytest.mark.asyncio
async def test_failed_extraction_keeps_the_uploaded_file(
    client: httpx.AsyncClient,
    tika_mock: respx.MockRouter,
    tmp_path: Path,
) -> None:
    tika_mock.put("http://tika.test/tika").respond(500)

    uploaded = await client.post(
        "/api/cv",
        files={"file": ("resume.pdf", build_resume_pdf(), "application/pdf")},
    )

    assert uploaded.status_code == 502
    assert list((tmp_path / "uploads").iterdir())


@pytest.mark.asyncio
async def test_job_description_requires_title_and_text(client: httpx.AsyncClient) -> None:
    rejected = await client.post("/api/jd", json={"title": "", "text": "Python"})
    assert rejected.status_code == 400

    created = await client.post("/api/jd", json={"title": "Engineer", "text": "Python and FastAPI"})
    assert created.status_code == 200
    job_id = created.json()["id"]

    detail = await client.get(f"/api/jd/{job_id}")
    assert detail.json()["title"] == "Engineer"
    assert detail.json()["text"] == "Python and FastAPI"

    listed = await client.get("/api/jd")
    assert listed.json()[0]["preview"].startswith("Python")

    updated = await client.put(f"/api/jd/{job_id}", json={"title": "Lead", "text": "Go"})
    assert updated.json() == {"ok": True}
    assert (await client.delete(f"/api/jd/{job_id}")).status_code == 200
    assert (await client.get(f"/api/jd/{job_id}")).status_code == 404


@pytest.mark.asyncio
async def test_analyze_stores_a_report(
    client: httpx.AsyncClient,
    fake_ollama: FakeOllamaGateway,
) -> None:
    cv_id = (
        await client.post(
            "/api/cv",
            files={"file": ("resume.pdf", build_resume_pdf(), "application/pdf")},
        )
    ).json()["id"]
    job_id = (await client.post("/api/jd", json={"title": "Engineer", "text": "Python"})).json()["id"]

    created = await client.post(
        "/api/analyze",
        json={"cvId": cv_id, "jdId": job_id, "model": "gpt-oss:20b"},
    )
    assert created.status_code == 200
    report_id = created.json()["reportId"]
    assert fake_ollama.generated[0][0] == "gpt-oss:20b"
    assert "commercial Applicant Tracking System" in fake_ollama.generated[0][1]

    listed = await client.get("/api/report")
    assert listed.json()[0]["id"] == report_id
    assert listed.json()[0]["score"] == 85
    assert listed.json()[0]["cvFilename"] == "resume.pdf"
    assert listed.json()[0]["jdTitle"] == "Engineer"

    detail = await client.get(f"/api/report/{report_id}")
    assert detail.status_code == 200
    payload = detail.json()
    assert payload["jsonReport"]["overall_score"] == 85
    assert "Parsing clarity" in payload["humanReport"]
    assert payload["resume"]["content"] == "Extracted resume text"
    assert payload["jobDescription"]["title"] == "Engineer"

    again = await client.post(f"/api/report/{report_id}/reanalyze", json={"model": "gemma4:26b"})
    assert again.status_code == 200
    assert again.json() == {"id": report_id, "status": "updated"}
    assert (await client.get(f"/api/report/{report_id}")).json()["model"] == "gemma4:26b"

    assert (await client.delete(f"/api/report/{report_id}")).status_code == 200
    assert (await client.get(f"/api/report/{report_id}")).status_code == 404


@pytest.mark.asyncio
async def test_ollama_routes(client: httpx.AsyncClient, fake_ollama: FakeOllamaGateway) -> None:
    tags = await client.get("/api/ollama/tags")
    assert tags.status_code == 200
    assert tags.json()["models"][0]["name"] == "gemma3:latest"
    assert tags.json()["models"][0]["details"]["family"] == "gemma"

    recommended = await client.get("/api/ollama/recommended-models")
    assert any(item["name"] == "gemma4:e4b" for item in recommended.json()["models"])
    assert all("mlx" not in item["name"] for item in recommended.json()["models"])

    missing = await client.post("/api/ollama/pull", json={"name": ""})
    assert missing.status_code == 400

    pulled = await client.post("/api/ollama/pull", json={"name": "gemma3:latest"})
    assert pulled.status_code == 200
    assert pulled.json()["success"] is True
    assert pulled.json()["status"] == "success"
    assert fake_ollama.pulled == ["gemma3:latest"]

    deleted = await client.request("DELETE", "/api/ollama/delete", json={"name": "gemma3:latest"})
    assert deleted.status_code == 200
    assert deleted.json()["success"] is True
    assert fake_ollama.deleted == ["gemma3:latest"]


@pytest.mark.asyncio
async def test_swagger_ui_uses_the_checked_in_spec(client: httpx.AsyncClient) -> None:
    page = await client.get("/api/docs")
    assert page.status_code == 200
    assert "swagger-ui" in page.text
    assert "swagger-ui-dist@5.32.2" in page.text
    assert "/api/openapi.json" in page.text
    spec = await client.get("/api/openapi.json")
    assert spec.status_code == 200
    assert spec.json()["openapi"] == "3.2.0"
    assert spec.json()["info"]["summary"]


@pytest.mark.asyncio
async def test_root_redirects_to_api_docs(client: httpx.AsyncClient) -> None:
    response = await client.get("/")
    assert response.status_code == 307
    assert response.headers["location"] == "/api/docs"
