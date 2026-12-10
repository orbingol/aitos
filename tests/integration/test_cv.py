"""CV upload against the running Tika service."""

import httpx
import pytest

from tests._fixtures.pdf import build_resume_pdf

pytestmark = pytest.mark.integration


@pytest.mark.asyncio
async def test_cv_list_is_an_array(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/cv")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


@pytest.mark.asyncio
async def test_cv_upload_stores_the_file(client: httpx.AsyncClient) -> None:
    response = await client.post(
        "/api/cv",
        files={"file": ("resume.pdf", build_resume_pdf(), "application/pdf")},
    )
    assert response.status_code == 200
    assert "id" in response.json()
    assert response.json()["filename"] == "resume.pdf"


@pytest.mark.asyncio
async def test_cv_upload_requires_a_file(client: httpx.AsyncClient) -> None:
    response = await client.post("/api/cv")
    assert response.status_code == 400
