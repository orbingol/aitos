"""The ``/uploads`` static mount."""

from pathlib import Path

import httpx
import pytest

from tests._helpers.http import UPLOADS

pytestmark = pytest.mark.unit


@pytest.mark.asyncio
async def test_uploads_mount_serves_stored_files(client: httpx.AsyncClient, tmp_path: Path) -> None:
    directory = tmp_path / "uploads"
    directory.mkdir(exist_ok=True)
    (directory / "resume.txt").write_text("stored resume", encoding="utf-8")

    served = await client.get(f"{UPLOADS}/resume.txt")
    missing = await client.get(f"{UPLOADS}/missing.txt")
    assert served.status_code == 200
    assert served.text == "stored resume"
    assert missing.status_code == 404
