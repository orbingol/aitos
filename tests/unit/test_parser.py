"""Model response splitting."""

import json

import pytest

from aitos.services.parser import ResponseParser
from tests.fakes import SAMPLE_ANALYSIS

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    "prefix",
    ["", "Here is the result:\n", "```json\n"],
)
def test_parser_reads_the_first_object(prefix: str) -> None:
    raw = prefix + json.dumps(SAMPLE_ANALYSIS) + "\n- Parsing clarity: ok"
    payload, report = ResponseParser().split(raw)
    assert payload["overall_score"] == 85
    assert "Parsing clarity" in report
    assert "```" not in report


def test_parser_rejects_text_without_json() -> None:
    with pytest.raises(ValueError, match="JSON start not found"):
        ResponseParser().split("no object here")
