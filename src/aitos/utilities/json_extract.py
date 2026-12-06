"""Split a model response into its JSON object and the following narrative."""

import json
from typing import Any

from aitos.utilities.text import clean_report_text


def split_json_and_report(output: str) -> tuple[dict[str, Any], str]:
    """Return the first brace-matched JSON object and the cleaned text after it."""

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
