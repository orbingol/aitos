"""Minimal one-page PDFs built in memory."""

from pathlib import Path


def build_resume_pdf(text: str = "Resume") -> bytes:
    """Return a one-page PDF whose only text is ``text``.

    The default value reproduces the historical resume fixture byte for byte.
    """
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 24 Tf 72 700 Td ({escaped}) Tj ET\n".encode("latin1")
    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /ProcSet [/PDF /Text] /Font << /F1 5 0 R >> >> >>\nendobj\n"),
        (f"4 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode("latin1") + stream + b"endstream\nendobj\n"),
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]
    content = b"%PDF-1.1\n"
    offsets: list[int] = []
    for pdf_object in objects:
        offsets.append(len(content))
        content += pdf_object
    xref_start = len(content)
    xref = f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("latin1")
    for offset in offsets:
        xref += f"{offset:010d} 00000 n \n".encode("latin1")
    trailer = f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n".encode("latin1")
    startxref = f"startxref\n{xref_start}\n%%EOF\n".encode("latin1")
    return content + xref + trailer + startxref


def build_empty_pdf() -> bytes:
    """Return a one-page PDF with no text operators."""
    return build_resume_pdf("")


def build_corrupt_pdf() -> bytes:
    """Return bytes that claim to be a PDF and are not one."""
    return b"%PDF-1.1\nthis is not a pdf\n"


def write_resume_pdf(directory: Path, *, name: str = "resume.pdf", text: str = "Resume") -> Path:
    """Write a generated PDF under ``directory`` and return its path."""
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    path.write_bytes(build_resume_pdf(text))
    return path
