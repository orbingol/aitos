"""Job description routes against the in-process app."""

import httpx
import pytest

from tests._helpers.http import JD

pytestmark = pytest.mark.unit


@pytest.mark.asyncio
async def test_job_description_requires_title_and_text(client: httpx.AsyncClient) -> None:
    rejected = await client.post(JD, json={"title": "", "text": "Python"})
    assert rejected.status_code == 400

    created = await client.post(
        JD,
        json={"title": "Engineer", "text": "Python and FastAPI", "description": "Backend role"},
    )
    assert created.status_code == 200
    job_id = created.json()["id"]

    detail = await client.get(f"{JD}/{job_id}")
    assert detail.json()["title"] == "Engineer"
    assert detail.json()["text"] == "Python and FastAPI"
    assert detail.json()["description"] == "Backend role"

    listed = await client.get(JD)
    assert "preview" not in listed.json()[0]
    assert listed.json()[0]["description"] == "Backend role"

    updated = await client.put(
        f"{JD}/{job_id}",
        json={"title": "Lead", "text": "Go", "description": ""},
    )
    assert updated.json() == {"ok": True}
    assert (await client.get(f"{JD}/{job_id}")).json()["description"] == ""
    assert (await client.delete(f"{JD}/{job_id}")).status_code == 200
    assert (await client.get(f"{JD}/{job_id}")).status_code == 404


@pytest.mark.asyncio
async def test_job_description_rejects_blank_text_before_blank_title(client: httpx.AsyncClient) -> None:
    blank_text = await client.post(JD, json={"title": "Engineer", "text": ""})
    both_blank = await client.post(JD, json={"title": "", "text": ""})
    assert blank_text.status_code == 400
    assert blank_text.json()["error"] == "text is required"
    assert both_blank.status_code == 400
    assert both_blank.json()["error"] == "text is required"


@pytest.mark.asyncio
async def test_missing_job_update_and_delete_are_not_found(client: httpx.AsyncClient) -> None:
    updated = await client.put(f"{JD}/missing", json={"title": "Lead", "text": "Go"})
    deleted = await client.delete(f"{JD}/missing")
    detail = await client.get(f"{JD}/missing")
    assert updated.status_code == 404
    assert updated.json()["error"] == "Job Description not found"
    assert deleted.status_code == 404
    assert deleted.json()["error"] == "Job Description not found"
    assert detail.status_code == 404
    assert detail.json()["error"] == "Job Description not found"
