"""Text extraction strategies."""

import zipfile
from pathlib import Path

import pytest
import respx

from aitos.gateways.tika import TikaClient
from aitos.services.extractor import ExtractorService
from tests.pdf_fixture import build_resume_pdf

pytestmark = pytest.mark.unit


@pytest.mark.asyncio
async def test_tika_extractor_cleans_markup(tmp_path: Path) -> None:
    source = tmp_path / "resume.pdf"
    source.write_bytes(build_resume_pdf())
    with respx.mock() as mock:
        mock.put("http://tika.test/tika").respond(200, text="<p>Hello&amp;there</p>")
        service = ExtractorService(TikaClient("http://tika.test", 1000), tika_enabled=True)
        text = await service.extract(source, "resume.pdf")
    assert "Hello" in text
    assert "<p>" not in text


@pytest.mark.asyncio
async def test_pdf_extractor_runs_when_tika_is_disabled(tmp_path: Path) -> None:
    source = tmp_path / "resume.pdf"
    source.write_bytes(build_resume_pdf())
    service = ExtractorService(TikaClient("http://tika.test", 1000), tika_enabled=False)
    text = await service.extract(source, "resume.pdf")
    assert "Resume" in text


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
    service = ExtractorService(TikaClient("http://tika.test", 1000), tika_enabled=False)
    assert "Docx resume" in await service.extract(source, "resume.docx")


@pytest.mark.asyncio
async def test_unknown_type_is_rejected_when_tika_is_disabled(tmp_path: Path) -> None:
    source = tmp_path / "notes.txt"
    source.write_text("plain", encoding="utf-8")
    service = ExtractorService(TikaClient("http://tika.test", 1000), tika_enabled=False)
    with pytest.raises(Exception, match="Unsupported file type"):
        await service.extract(source, "notes.txt")
