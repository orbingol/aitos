"""Text cleanup."""

import pytest

from aitos.utilities.text import clean_extracted_text, clean_report_text

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("", ""),
        (None, ""),
        ("<p>Hello&nbsp;there</p>", "Hello there"),
        ("```json\n{}\n```\n- Parsing clarity: ok", "- Parsing clarity: ok"),
    ],
)
def test_clean_report_text_removes_fences(raw: str | None, expected: str) -> None:
    if raw is None or "```" in raw:
        assert clean_report_text(raw) == expected
    else:
        assert clean_extracted_text(raw) == expected


def test_extracted_text_keeps_a_section_break() -> None:
    cleaned = clean_extracted_text("intro\nEXPERIENCE\nBuilt things")
    assert "EXPERIENCE" in cleaned
    assert "\n\nEXPERIENCE\n\n" in cleaned
