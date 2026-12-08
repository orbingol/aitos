"""Text extraction strategies."""

import zipfile
from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest
import respx
from fastapi import FastAPI

from aitos.api.errors import ErrorHandlers
from aitos.app import AitosApplication
from aitos.config import Settings
from aitos.gateways.tika import TikaClient
from aitos.services.errors import (
    EmptyTextError,
    ExtractionFailedError,
    InputFileError,
    UnsupportedFileError,
)
from aitos.services.extractor import ExtractionResult, ExtractorMode, ExtractorService
from tests._fixtures.pdf import build_resume_pdf

pytestmark = pytest.mark.unit

_REPO_ROOT = Path(__file__).resolve().parents[2]


def _service(mode: ExtractorMode) -> ExtractorService:
    return ExtractorService(TikaClient("http://tika.test", 1000), mode)


@pytest.mark.asyncio
async def test_tika_extractor_cleans_markup(tmp_path: Path) -> None:
    source = tmp_path / "resume.pdf"
    source.write_bytes(build_resume_pdf())
    with respx.mock() as mock:
        mock.put("http://tika.test/tika").respond(200, text="<p>Hello&amp;there</p>")
        result = await _service("tika").extract_result(source, "resume.pdf")
    assert result.backend == "tika"
    assert "Hello" in result.text
    assert "<p>" not in result.text


@pytest.mark.asyncio
async def test_pdf_extractor_runs_when_tika_is_disabled(tmp_path: Path) -> None:
    source = tmp_path / "resume.pdf"
    source.write_bytes(build_resume_pdf())
    with respx.mock():
        result = await _service("local").extract_result(source, "resume.pdf")
    assert result.backend == "local"
    assert "Resume" in result.text


@pytest.mark.asyncio
async def test_docx_extractor_runs_when_tika_is_disabled(tmp_path: Path) -> None:
    source = tmp_path / "resume.docx"
    document = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:body><w:p><w:r><w:t>Docx resume</w:t></w:r></w:p></w:body>
</w:document>"""
    content_types = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" '
        'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        "</Types>"
    )
    relationships = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="word/document.xml"/>'
        "</Relationships>"
    )
    with zipfile.ZipFile(source, "w") as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", relationships)
        archive.writestr("word/document.xml", document)
    with respx.mock():
        result = await _service("local").extract_result(source, "resume.docx")
    assert result.backend == "local"
    assert "Docx resume" in result.text


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ["tika", "local", "auto"])
async def test_txt_files_are_read_directly(tmp_path: Path, mode: ExtractorMode) -> None:
    source = tmp_path / "upload.bin"
    source.write_text("plain resume\n", encoding="utf-8")
    with respx.mock(assert_all_called=False) as mock:
        version = mock.get("http://tika.test/version").respond(200, text="Apache Tika")
        service = _service(mode)
        result = await service.extract_result(source, "Notes.TXT")
        text = await service.extract(source, "Notes.TXT")
    assert result == ExtractionResult(text="plain resume\n", backend="text")
    assert text == result.text
    assert version.call_count == (1 if mode == "auto" else 0)


@pytest.mark.asyncio
async def test_path_suffix_is_used_when_the_original_name_is_omitted(tmp_path: Path) -> None:
    source = tmp_path / "notes.txt"
    source.write_text("plain", encoding="utf-8")
    with respx.mock():
        result = await _service("tika").extract_result(source)
    assert result == ExtractionResult(text="plain", backend="text")


@pytest.mark.asyncio
@pytest.mark.parametrize("contents", ["", " \n\t"])
async def test_empty_text_raises_empty_text_error(tmp_path: Path, contents: str) -> None:
    source = tmp_path / "blank.txt"
    source.write_text(contents, encoding="utf-8")
    with respx.mock(), pytest.raises(EmptyTextError, match="Extraction produced no text"):
        await _service("local").extract(source, "blank.txt")


@pytest.mark.asyncio
async def test_blank_tika_response_raises_empty_text_error(tmp_path: Path) -> None:
    source = tmp_path / "resume.pdf"
    source.write_bytes(build_resume_pdf())
    with respx.mock() as mock:
        mock.put("http://tika.test/tika").respond(200, text="<p> &amp; </p>")
        with pytest.raises(EmptyTextError, match="Extraction produced no text"):
            await _service("tika").extract_result(source, "resume.pdf")


@pytest.mark.asyncio
async def test_unsupported_extension_in_local_mode_raises(tmp_path: Path) -> None:
    source = tmp_path / "notes.rtf"
    source.write_text("{\\rtf1 hi}", encoding="utf-8")
    with respx.mock(), pytest.raises(UnsupportedFileError, match="Unsupported file type: rtf"):
        await _service("local").extract(source, "notes.rtf")


@pytest.mark.asyncio
async def test_tika_mode_reads_other_extensions(tmp_path: Path) -> None:
    source = tmp_path / "notes.rtf"
    source.write_bytes(b"{\\rtf1 hi}")
    with respx.mock() as mock:
        mock.put("http://tika.test/tika").respond(200, text="Rtf body")
        result = await _service("tika").extract_result(source, "notes.rtf")
    assert result.backend == "tika"
    assert result.text == "Rtf body"


@pytest.mark.asyncio
async def test_auto_uses_tika_when_healthy(tmp_path: Path) -> None:
    source = tmp_path / "resume.pdf"
    source.write_bytes(build_resume_pdf())
    with respx.mock() as mock:
        version = mock.get("http://tika.test/version").respond(200, text="Apache Tika")
        put = mock.put("http://tika.test/tika").respond(200, text="<p>Hello&amp;there</p>")
        first = _service("auto")
        second = _service("auto")
        result = await first.extract_result(source, "resume.pdf")
        again = await first.extract_result(source, "resume.pdf")
        other = await second.extract_result(source, "resume.pdf")
    assert result.backend == "tika"
    assert again.backend == "tika"
    assert other.backend == "tika"
    assert "Hello" in result.text
    assert "<p>" not in result.text
    assert version.call_count == 2
    assert put.call_count == 3


@pytest.mark.asyncio
async def test_auto_uses_local_reader_when_tika_is_unhealthy(tmp_path: Path) -> None:
    source = tmp_path / "resume.pdf"
    source.write_bytes(build_resume_pdf())
    with respx.mock() as mock:
        version = mock.get("http://tika.test/version").respond(503)
        service = _service("auto")
        first = await service.extract_result(source, "resume.pdf")
        second = await service.extract_result(source, "resume.pdf")
    assert first.backend == "local"
    assert second.backend == "local"
    assert "Resume" in first.text
    assert "Resume" in second.text
    assert version.call_count == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status_code", "error_type", "match"),
    [
        (415, UnsupportedFileError, "Unsupported Media Type"),
        (500, ExtractionFailedError, "Internal Server Error"),
    ],
)
async def test_tika_http_errors_map_to_service_errors(
    tmp_path: Path,
    status_code: int,
    error_type: type[Exception],
    match: str,
) -> None:
    source = tmp_path / "resume.pdf"
    source.write_bytes(build_resume_pdf())
    with respx.mock() as mock:
        mock.put("http://tika.test/tika").respond(status_code)
        with pytest.raises(error_type, match=match):
            await _service("tika").extract(source, "resume.pdf")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("exc", "match"),
    [
        (httpx.TimeoutException("slow"), "timed out"),
        (httpx.ConnectError("down"), "Tika extraction failed"),
    ],
)
async def test_tika_transport_errors_raise_extraction_failed(
    tmp_path: Path,
    exc: Exception,
    match: str,
) -> None:
    source = tmp_path / "resume.pdf"
    source.write_bytes(build_resume_pdf())
    with respx.mock() as mock:
        mock.put("http://tika.test/tika").mock(side_effect=exc)
        with pytest.raises(ExtractionFailedError, match=match):
            await _service("tika").extract(source, "resume.pdf")


@pytest.mark.asyncio
async def test_missing_file_raises_input_file_error(tmp_path: Path) -> None:
    missing = tmp_path / "missing.txt"
    with pytest.raises(InputFileError, match="Input file not found"):
        await _service("local").extract(missing, "missing.txt")


@pytest.mark.asyncio
async def test_corrupt_pdf_raises_extraction_failed_error(tmp_path: Path) -> None:
    source = tmp_path / "resume.pdf"
    source.write_bytes(b"not a pdf")
    with respx.mock(), pytest.raises(ExtractionFailedError, match="PDF extraction failed"):
        await _service("local").extract(source, "resume.pdf")


@pytest.fixture
async def local_client(
    migrated_database_url: str,
    tmp_path: Path,
) -> AsyncIterator[httpx.AsyncClient]:
    settings = Settings(
        database_url=migrated_database_url,
        uploads_dir=str(tmp_path / "uploads"),
        tika_enable=False,
        tika_url="http://tika.test",
        tika_timeout_ms=1000,
        ollama_url="http://ollama.test",
        prompts_dir=str(_REPO_ROOT / "src" / "aitos" / "prompts"),
        openapi_path=str(_REPO_ROOT / "contracts" / "openapi.yaml"),
    )
    app = AitosApplication(settings).build()
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
            yield http


@pytest.mark.asyncio
async def test_unsupported_upload_returns_400(local_client: httpx.AsyncClient) -> None:
    response = await local_client.post(
        "/api/cv",
        files={"file": ("notes.rtf", b"{\\rtf1 hi}", "application/rtf")},
    )
    assert response.status_code == 400
    assert response.json() == {
        "error": "Unsupported file type: rtf. Enable Tika or upload PDF/DOCX.",
    }


@pytest.mark.asyncio
async def test_empty_upload_returns_400(local_client: httpx.AsyncClient) -> None:
    response = await local_client.post(
        "/api/cv",
        files={"file": ("blank.txt", b"  \n", "text/plain")},
    )
    assert response.status_code == 400
    assert response.json() == {"error": "Extraction produced no text"}


@pytest.mark.asyncio
async def test_failed_pdf_upload_returns_502(local_client: httpx.AsyncClient) -> None:
    response = await local_client.post(
        "/api/cv",
        files={"file": ("resume.pdf", b"not a pdf", "application/pdf")},
    )
    assert response.status_code == 502
    assert response.json() == {"error": "PDF extraction failed"}


@pytest.mark.asyncio
async def test_input_file_error_returns_400() -> None:
    app = FastAPI()
    ErrorHandlers().register(app)

    @app.get("/read")
    async def read() -> None:
        raise InputFileError("Input file not found: cv.txt")

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
        response = await http.get("/read")
    assert response.status_code == 400
    assert response.json() == {"error": "Input file not found: cv.txt"}
