"""Minimal one-page PDF, ported from the previous Jest fixture."""


def build_resume_pdf() -> bytes:
    stream = b"BT /F1 24 Tf 72 700 Td (Resume) Tj ET\n"
    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Contents 4 0 R /Resources << /ProcSet [/PDF /Text] /Font << /F1 5 0 R >> >> >>\nendobj\n",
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
