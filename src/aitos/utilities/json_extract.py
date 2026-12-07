"""Split a model response into its JSON object and the following narrative.

``ResponseParser.split`` delegates here after Ollama returns. The object is the
score payload. The text after the matching closing brace is cleaned and
returned as the human-readable report.
"""

import json
from typing import Any

from aitos.utilities.text import clean_report_text


def split_json_and_report(output: str) -> tuple[dict[str, Any], str]:
    """Return the first brace-matched JSON object and the cleaned text after it.

    Args:
        output: Raw model completion. Text before the first ``{`` is ignored.

    Returns:
        The parsed object and the cleaned narrative. The narrative may be
        empty.

    Raises:
        ValueError: No object is found, the braces do not balance, the value
            is not a mapping, or the object is not valid JSON. The message is
            ``JSON start not found in model output`` when ``{`` is missing,
            and ``Failed to parse JSON from model output`` otherwise.
    """
    if not output:
        raise ValueError("JSON start not found in model output")
    start = output.find("{")
    if start == -1:
        raise ValueError("JSON start not found in model output")

    depth = 0
    for index in range(start, len(output)):
        character = output[index]
        if character == "{":
            depth += 1
        elif character == "}":
            depth -= 1
        if depth == 0:
            snippet = output[start : index + 1]
            try:
                parsed = json.loads(snippet)
            except json.JSONDecodeError as exc:
                raise ValueError("Failed to parse JSON from model output") from exc
            if not isinstance(parsed, dict):
                raise ValueError("Failed to parse JSON from model output")
            report = clean_report_text(output[index + 1 :].strip())
            return parsed, report
    raise ValueError("Failed to parse JSON from model output")
