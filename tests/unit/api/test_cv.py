"""Resume routes against the in-process app."""

from pathlib import Path

import httpx
import pytest
import respx

from aitos.api.routers.cv import _discard_upload
from tests._fixtures.pdf import build_resume_pdf
from tests._helpers.http import CV

pytestmark = pytest.mark.unit


def _pdf(name: str = "resume.pdf") -> tuple[str, bytes, str]:
    return (name, build_resume_pdf(), "application/pdf")


@pytest.mark.asyncio
async def test_cv_upload_list_update_and_delete(client: httpx.AsyncClient, tmp_path: Path) -> None:
    empty = await client.get(CV)
    assert empty.status_code == 200
    assert empty.json() == []

    missing = await client.post(CV)
    assert missing.status_code == 400
    assert "error" in missing.json()

    uploaded = await client.post(CV, files={"file": _pdf()})
    assert uploaded.status_code == 200
    body = uploaded.json()
    assert body["filename"] == "resume.pdf"
    assert body["preview"] == "Extracted resume text"
    cv_id = body["id"]

    detail = await client.get(f"{CV}/{cv_id}")
    assert detail.status_code == 200
    assert detail.json()["text"] == "Extracted resume text"
    assert detail.json()["content"] == "Extracted resume text"

    updated = await client.put(f"{CV}/{cv_id}", json={"content": "Edited resume"})
    assert updated.status_code == 200
    assert updated.json() == {"ok": True}
    assert (await client.get(f"{CV}/{cv_id}")).json()["text"] == "Edited resume"

    listed = await client.get(f"{CV}/")
    assert listed.status_code == 200
    assert listed.json()[0]["preview"] == "Edited resume"

    deleted = await client.delete(f"{CV}/{cv_id}")
    assert deleted.status_code == 200
    assert (await client.get(f"{CV}/{cv_id}")).status_code == 404
    assert list((tmp_path / "uploads").iterdir()) == []


@pytest.mark.asyncio
async def test_failed_extraction_keeps_the_uploaded_file(
    client: httpx.AsyncClient,
    tika_mock: respx.MockRouter,
    tmp_path: Path,
) -> None:
    tika_mock.put("http://tika.test/tika").respond(500)

    uploaded = await client.post(CV, files={"file": _pdf()})

    assert uploaded.status_code == 502
    assert list((tmp_path / "uploads").iterdir())


@pytest.mark.asyncio
async def test_upload_without_a_filename_is_rejected(client: httpx.AsyncClient) -> None:
    pdf = build_resume_pdf()
    boundary = "----aitos"
    payload = (
        (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename=""\r\nContent-Type: application/pdf\r\n\r\n').encode() + pdf + f"\r\n--{boundary}--\r\n".encode()
    )
    uploaded = await client.post(
        CV,
        content=payload,
        headers={"content-type": f"multipart/form-data; boundary={boundary}"},
    )
    assert uploaded.status_code == 400
    assert uploaded.json()["error"] == "File is required"


@pytest.mark.asyncio
async def test_upload_without_a_suffix_is_stored(client: httpx.AsyncClient) -> None:
    uploaded = await client.post(CV, files={"file": _pdf("resume")})
    assert uploaded.status_code == 200
    assert uploaded.json()["filename"] == "resume"


@pytest.mark.asyncio
async def test_missing_cv_update_and_delete_are_not_found(client: httpx.AsyncClient) -> None:
    updated = await client.put(f"{CV}/missing", json={"content": "Edited resume"})
    deleted = await client.delete(f"{CV}/missing")
    assert updated.status_code == 404
    assert updated.json()["error"] == "CV not found"
    assert deleted.status_code == 404
    assert deleted.json()["error"] == "CV not found"


def test_discard_upload_logs_an_os_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    path = tmp_path / "resume.pdf"
    path.write_bytes(build_resume_pdf())

    def refuse(self: Path, missing_ok: bool = False) -> None:
        raise OSError("busy")

    monkeypatch.setattr(Path, "unlink", refuse)
    with caplog.at_level("WARNING"):
        _discard_upload(path)
    assert "could not be removed" in caplog.text
