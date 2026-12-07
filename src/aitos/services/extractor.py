"""Turn an uploaded resume into plain text.

CV upload calls ``ExtractorService`` before the resume text is stored. The CLI
uses the same reader for a resume, a job description, and the files in a
tailored-CV build. ``.txt`` files are decoded as UTF-8. PDF and DOCX go to
Tika or to pypdf and mammoth, depending on the mode.
"""

from dataclasses import dataclass
from http import HTTPStatus
from pathlib import Path
from typing import Literal

import mammoth
from pypdf import PdfReader

from aitos.gateways.tika import TikaClient
from aitos.services.errors import (
    EmptyTextError,
    ExtractionFailedError,
    InputFileError,
    UnsupportedFileError,
)
from aitos.utilities.text import clean_extracted_text

ExtractorMode = Literal["tika", "local", "auto"]
_MODES = ("tika", "local", "auto")
_SERVER_ERROR_REASONS = {status.phrase for status in HTTPStatus if status >= 500}


@dataclass(frozen=True)
class ExtractionResult:
    """Text from one file and the reader that produced it.

    Args:
        text: Extracted text. Empty input is rejected before a result is built.
        backend: ``text`` for a UTF-8 file, ``tika`` for Apache Tika, and
            ``local`` for pypdf or mammoth.
    """

    text: str
    backend: Literal["tika", "local", "text"]


class ExtractorService:
    """Choose a reader for one uploaded file.

    ``.txt`` files are decoded as UTF-8. ``tika`` sends every other file to
    Apache Tika. ``local`` reads PDF with pypdf and DOCX with mammoth. ``auto``
    checks ``TikaClient.healthy`` once on the first extraction and caches that
    result, then uses Tika or the local readers.

    Args:
        tika: Client used when the mode selects Apache Tika.
        mode: ``auto``, ``tika``, or ``local``.

    Raises:
        ValueError: ``mode`` is not one of those three values. The message
            starts with ``Unknown extractor mode``.
    """

    def __init__(self, tika: TikaClient, mode: ExtractorMode) -> None:
        if mode not in _MODES:
            raise ValueError(f"Unknown extractor mode: {mode}")
        self._tika = tika
        self._mode: ExtractorMode = mode
        self._tika_healthy: bool | None = None

    async def extract(self, path: Path, original_name: str | None = None) -> str:
        """Return the text of ``path``.

        ``original_name`` supplies the extension.

        Args:
            path: File to read.
            original_name: Name whose suffix selects the reader. The comparison
                is case-insensitive. ``None`` uses the name of ``path``.

        Returns:
            The extracted text.

        Raises:
            InputFileError: The path is missing, not a file, unreadable, or not
                valid UTF-8.
            UnsupportedFileError: The suffix is not txt, pdf, or docx while
                Tika is not used, or Tika refused the file.
            EmptyTextError: Extraction produced no text after stripping
                whitespace.
            ExtractionFailedError: Tika, pypdf, or mammoth failed while reading
                the file.
        """
        return (await self.extract_result(path, original_name)).text

    async def extract_result(
        self,
        path: Path,
        original_name: str | None = None,
    ) -> ExtractionResult:
        """Return the text and the reader that produced it.

        ``original_name`` supplies the extension.

        Args:
            path: File to read.
            original_name: Name whose suffix selects the reader. The comparison
                is case-insensitive. ``None`` uses the name of ``path``.

        Returns:
            The extracted text and the reader name: ``text``, ``tika``, or
            ``local``.

        Raises:
            InputFileError: The path is missing, not a file, unreadable, or not
                valid UTF-8.
            UnsupportedFileError: The suffix is not txt, pdf, or docx while
                Tika is not used, or Tika refused the file.
            EmptyTextError: Extraction produced no text after stripping
                whitespace.
            ExtractionFailedError: Tika, pypdf, or mammoth failed while reading
                the file.
        """
        use_tika = await self._use_tika()
        extension = _extension(path, original_name)
        if extension == "txt":
            return ExtractionResult(text=self._read_text(path), backend="text")
        if use_tika:
            return ExtractionResult(text=await self._read_tika(path), backend="tika")
        if extension == "pdf":
            return ExtractionResult(text=self._read_pdf(path), backend="local")
        if extension == "docx":
            return ExtractionResult(text=self._read_docx(path), backend="local")
        shown = extension or "unknown"
        raise UnsupportedFileError(f"Unsupported file type: {shown}. Enable Tika or upload PDF/DOCX.")

    async def _use_tika(self) -> bool:
        if self._mode == "local":
            return False
        if self._mode == "tika":
            return True
        cached = self._tika_healthy
        if cached is None:
            cached = await self._tika.healthy()
            self._tika_healthy = cached
        return cached

    def _read_text(self, path: Path) -> str:
        _ensure_file(path)
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError as exc:
            raise InputFileError(f"Input file is not valid UTF-8: {path.name}") from exc
        except OSError as exc:
            raise InputFileError(f"Input file is unreadable: {path.name}") from exc
        return _require_text(text)

    async def _read_tika(self, path: Path) -> str:
        data = _read_bytes(path)
        try:
            raw = await self._tika.extract_text(data)
        except TimeoutError as exc:
            raise ExtractionFailedError(str(exc)) from exc
        except RuntimeError as exc:
            raise _tika_failure(exc) from exc
        except Exception as exc:
            raise ExtractionFailedError("Tika extraction failed") from exc
        return _require_text(clean_extracted_text(raw))

    def _read_pdf(self, path: Path) -> str:
        _ensure_file(path)
        try:
            reader = PdfReader(str(path))
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
        except OSError as exc:
            raise InputFileError(f"Input file is unreadable: {path.name}") from exc
        except Exception as exc:
            raise ExtractionFailedError("PDF extraction failed") from exc
        return _require_text(text)

    def _read_docx(self, path: Path) -> str:
        _ensure_file(path)
        try:
            with path.open("rb") as handle:
                result = mammoth.extract_raw_text(handle)
            text = result.value or ""
        except OSError as exc:
            raise InputFileError(f"Input file is unreadable: {path.name}") from exc
        except Exception as exc:
            raise ExtractionFailedError("DOCX extraction failed") from exc
        return _require_text(text)


def _extension(path: Path, original_name: str | None) -> str:
    name = original_name if original_name else path.name
    return Path(name).suffix.lower().lstrip(".")


def _ensure_file(path: Path) -> None:
    if path.is_file():
        return
    if path.exists():
        raise InputFileError(f"Input path is not a file: {path.name}")
    raise InputFileError(f"Input file not found: {path.name}")


def _read_bytes(path: Path) -> bytes:
    _ensure_file(path)
    try:
        return path.read_bytes()
    except OSError as exc:
        raise InputFileError(f"Input file is unreadable: {path.name}") from exc


def _require_text(text: str) -> str:
    if text.strip():
        return text
    raise EmptyTextError("Extraction produced no text")


def _tika_failure(exc: RuntimeError) -> UnsupportedFileError | ExtractionFailedError:
    message = str(exc)
    prefix = "Tika server error: "
    if not message.startswith(prefix):
        return ExtractionFailedError("Tika extraction failed")
    reason = message.removeprefix(prefix)
    if reason in _SERVER_ERROR_REASONS:
        return ExtractionFailedError(message)
    return UnsupportedFileError(message)
