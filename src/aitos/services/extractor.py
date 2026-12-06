"""Turn an uploaded resume into plain text."""

from abc import ABC, abstractmethod
from pathlib import Path

import mammoth
from pypdf import PdfReader

from aitos.api.errors import BadRequestError
from aitos.gateways.tika import TikaClient
from aitos.utilities.text import clean_extracted_text


class TextExtractor(ABC):
    """One way to read text out of a file on disk."""

    @abstractmethod
    async def extract(self, path: Path) -> str:
        """Return the text contained in ``path``."""


class TikaExtractor(TextExtractor):
    """Send the file bytes to Apache Tika."""

    def __init__(self, client: TikaClient) -> None:
        self._client = client

    async def extract(self, path: Path) -> str:
        text = await self._client.extract_text(path.read_bytes())
        return clean_extracted_text(text)


class PdfExtractor(TextExtractor):
    """Read a PDF with pypdf when Tika is disabled."""

    async def extract(self, path: Path) -> str:
        reader = PdfReader(str(path))
        return "\n".join(page.extract_text() or "" for page in reader.pages)


class DocxExtractor(TextExtractor):
    """Read a DOCX with mammoth when Tika is disabled."""

    async def extract(self, path: Path) -> str:
        with path.open("rb") as handle:
            result = mammoth.extract_raw_text(handle)
        return result.value or ""


class ExtractorService:
    """Choose Tika, or a local PDF/DOCX reader, from the file and settings."""

    def __init__(self, tika: TikaClient, tika_enabled: bool) -> None:
        self._tika_enabled = tika_enabled
        self._tika = TikaExtractor(tika)
        self._pdf = PdfExtractor()
        self._docx = DocxExtractor()

    async def extract(self, path: Path, original_name: str) -> str:
        if self._tika_enabled:
            return await self._tika.extract(path)
        extension = Path(original_name).suffix.lower().lstrip(".")
        if extension == "pdf":
            return await self._pdf.extract(path)
        if extension == "docx":
            return await self._docx.extract(path)
        raise BadRequestError(f"Unsupported file type: {extension}. Enable Tika or upload PDF/DOCX.")
