"""Report routes against the in-process app."""

import json

import httpx
import pytest
from sqlalchemy import update

from aitos.db.database import Database
from aitos.db.models import JobDescription, Report
from tests._fixtures.pdf import build_resume_pdf
from tests._helpers.http import ANALYZE, CV, JD, REPORT

pytestmark = pytest.mark.unit


def _pdf() -> tuple[str, bytes, str]:
    return ("resume.pdf", build_resume_pdf(), "application/pdf")


async def _report_id(client: httpx.AsyncClient) -> str:
    cv_id = (await client.post(CV, files={"file": _pdf()})).json()["id"]
    job_id = (await client.post(JD, json={"title": "Engineer", "text": "Python"})).json()["id"]
    created = await client.post(
        ANALYZE,
        json={"cvId": cv_id, "jdId": job_id, "model": "gpt-oss:20b"},
    )
    return created.json()["reportId"]


@pytest.mark.asyncio
async def test_report_list_read_reanalyze_and_delete(client: httpx.AsyncClient) -> None:
    report_id = await _report_id(client)

    listed = await client.get(REPORT)
    assert listed.json()[0]["id"] == report_id
    assert listed.json()[0]["name"] == "Report 1"
    assert listed.json()[0]["provider"] == "ollama"
    assert listed.json()[0]["score"] == 85
    assert listed.json()[0]["cvFilename"] == "resume.pdf"
    assert listed.json()[0]["jdTitle"] == "Engineer"

    detail = await client.get(f"{REPORT}/{report_id}")
    assert detail.status_code == 200
    payload = detail.json()
    assert payload["name"] == "Report 1"
    assert payload["provider"] == "ollama"
    assert payload["jsonReport"]["overall_score"] == 85
    assert "Parsing clarity" in payload["humanReport"]
    assert payload["resume"]["content"] == "Extracted resume text"
    assert payload["jobDescription"]["title"] == "Engineer"

    renamed = await client.put(f"{REPORT}/{report_id}", json={"name": "Staff match"})
    assert renamed.status_code == 200
    assert renamed.json() == {"ok": True}
    assert (await client.get(f"{REPORT}/{report_id}")).json()["name"] == "Staff match"
    assert (await client.get(REPORT)).json()[0]["name"] == "Staff match"

    again = await client.post(f"{REPORT}/{report_id}/reanalyze", json={"model": "gemma4:26b"})
    assert again.status_code == 200
    assert again.json() == {"id": report_id, "status": "updated"}
    reread = (await client.get(f"{REPORT}/{report_id}")).json()
    assert reread["model"] == "gemma4:26b"
    assert reread["provider"] == "ollama"
    assert reread["name"] == "Staff match"

    assert (await client.delete(f"{REPORT}/{report_id}")).status_code == 200
    assert (await client.get(f"{REPORT}/{report_id}")).status_code == 404


@pytest.mark.asyncio
async def test_missing_report_reads_and_reanalysis_are_not_found(client: httpx.AsyncClient) -> None:
    detail = await client.get(f"{REPORT}/missing")
    updated = await client.put(f"{REPORT}/missing", json={"name": "Gone"})
    blank_name = await client.put(f"{REPORT}/missing", json={"name": "  "})
    deleted = await client.delete(f"{REPORT}/missing")
    blank_model = await client.post(f"{REPORT}/missing/reanalyze", json={"model": ""})
    missing = await client.post(f"{REPORT}/missing/reanalyze", json={"model": "gemma3:latest"})
    assert detail.status_code == 404
    assert detail.json()["error"] == "Report not found"
    assert updated.status_code == 404
    assert updated.json()["error"] == "Report not found"
    assert blank_name.status_code == 400
    assert blank_name.json()["error"] == "name is required"
    assert deleted.status_code == 404
    assert deleted.json()["error"] == "Report not found"
    assert blank_model.status_code == 400
    assert blank_model.json()["error"] == "Model is required"
    assert missing.status_code == 404
    assert missing.json()["error"] == "Report not found"


@pytest.mark.asyncio
async def test_report_list_fills_a_blank_title_and_a_non_numeric_score(
    client: httpx.AsyncClient,
    migrated_database_url: str,
) -> None:
    report_id = await _report_id(client)
    database = Database(migrated_database_url)
    async with database.session_scope() as session:
        await session.execute(update(JobDescription).values(title=""))
        await session.execute(update(Report).where(Report.id == report_id).values(json_report=json.dumps({"overall_score": "n/a"})))
    await database.dispose()

    listed = (await client.get(REPORT)).json()[0]
    assert listed["jdTitle"].startswith("JD ")
    assert listed["jdTitle"].endswith("...")
    assert listed["score"] == 0

    detail = await client.get(f"{REPORT}/{report_id}")
    assert detail.json()["jsonReport"] == {"overall_score": "n/a"}
