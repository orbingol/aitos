"""Analysis route against the in-process app and the fake Ollama gateway."""

import httpx
import pytest

from tests._fixtures.pdf import build_resume_pdf
from tests._helpers.http import ANALYZE, CV, JD, REPORT
from tests.fakes import FakeOllamaGateway

pytestmark = pytest.mark.unit


def _pdf() -> tuple[str, bytes, str]:
    return ("resume.pdf", build_resume_pdf(), "application/pdf")


async def _ids(client: httpx.AsyncClient) -> tuple[str, str]:
    cv_id = (await client.post(CV, files={"file": _pdf()})).json()["id"]
    job_id = (await client.post(JD, json={"title": "Engineer", "text": "Python"})).json()["id"]
    return cv_id, job_id


@pytest.mark.asyncio
async def test_analyze_stores_a_report(
    client: httpx.AsyncClient,
    fake_ollama: FakeOllamaGateway,
) -> None:
    cv_id, job_id = await _ids(client)

    created = await client.post(
        ANALYZE,
        json={"cvId": cv_id, "jdId": job_id, "model": "gpt-oss:20b"},
    )
    assert created.status_code == 200
    report_id = created.json()["reportId"]
    assert fake_ollama.generated[0][0] == "gpt-oss:20b"
    assert "commercial Applicant Tracking System" in fake_ollama.generated[0][1]

    listed = await client.get(REPORT)
    assert listed.json()[0]["id"] == report_id
    assert listed.json()[0]["provider"] == "ollama"
    assert listed.json()[0]["score"] == 85
    assert listed.json()[0]["cvFilename"] == "resume.pdf"
    assert listed.json()[0]["name"] == "Report 1"
    assert listed.json()[0]["jdTitle"] == "Engineer"

    detail = await client.get(f"{REPORT}/{report_id}")
    assert detail.status_code == 200
    payload = detail.json()
    assert payload["provider"] == "ollama"
    assert payload["jsonReport"]["overall_score"] == 85
    assert "Parsing clarity" in payload["humanReport"]
    assert payload["resume"]["content"] == "Extracted resume text"
    assert payload["jobDescription"]["title"] == "Engineer"

    again = await client.post(f"{REPORT}/{report_id}/reanalyze", json={"model": "gemma4:26b"})
    assert again.status_code == 200
    assert again.json() == {"id": report_id, "status": "updated"}
    reread = (await client.get(f"{REPORT}/{report_id}")).json()
    assert reread["model"] == "gemma4:26b"
    assert reread["provider"] == "ollama"

    assert (await client.delete(f"{REPORT}/{report_id}")).status_code == 200
    assert (await client.get(f"{REPORT}/{report_id}")).status_code == 404


@pytest.mark.asyncio
async def test_unknown_provider_on_analyze_and_reanalyze_is_not_found(client: httpx.AsyncClient) -> None:
    cv_id, job_id = await _ids(client)
    created = await client.post(
        ANALYZE,
        json={"cvId": cv_id, "jdId": job_id, "model": "gemma3:latest", "provider": "missing"},
    )
    assert created.status_code == 404
    assert created.json()["error"] == "Provider not found"

    stored = await client.post(
        ANALYZE,
        json={"cvId": cv_id, "jdId": job_id, "model": "gemma3:latest"},
    )
    assert stored.status_code == 200
    again = await client.post(
        f"{REPORT}/{stored.json()['reportId']}/reanalyze",
        json={"model": "gemma3:latest", "provider": "missing"},
    )
    assert again.status_code == 404
    assert again.json()["error"] == "Provider not found"


@pytest.mark.asyncio
async def test_blank_provider_is_stored_as_ollama(client: httpx.AsyncClient) -> None:
    cv_id, job_id = await _ids(client)
    created = await client.post(
        ANALYZE,
        json={"cvId": cv_id, "jdId": job_id, "model": "gpt-oss:20b", "provider": ""},
    )
    assert created.status_code == 200
    report_id = created.json()["reportId"]
    assert (await client.get(f"{REPORT}/{report_id}")).json()["provider"] == "ollama"

    again = await client.post(
        f"{REPORT}/{report_id}/reanalyze",
        json={"model": "gemma4:26b", "provider": ""},
    )
    assert again.status_code == 200
    assert (await client.get(f"{REPORT}/{report_id}")).json()["provider"] == "ollama"


@pytest.mark.asyncio
async def test_analyze_requires_ids_and_a_model(client: httpx.AsyncClient) -> None:
    rejected = await client.post(ANALYZE, json={"cvId": "cv", "jdId": "jd", "model": ""})
    assert rejected.status_code == 400
    assert rejected.json()["error"] == "cvId, jdId, model are required"


@pytest.mark.asyncio
async def test_analyze_reports_a_missing_resume_or_job(client: httpx.AsyncClient, caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level("ERROR"), pytest.raises(RuntimeError, match="CV or Job Description not found"):
        await client.post(
            ANALYZE,
            json={"cvId": "missing-cv", "jdId": "missing-jd", "model": "gemma3:latest"},
        )
    assert "Unhandled error on POST /api/analyze" in caplog.text
