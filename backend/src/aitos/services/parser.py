"""Parse the JSON-plus-narrative shape the prompts ask the model for."""

from typing import Any

from aitos.utilities.json_extract import split_json_and_report


class ResponseParser:
    """Split a model response into a score object and a human-readable report."""

    def split(self, output: str) -> tuple[dict[str, Any], str]:
        return split_json_and_report(output)
