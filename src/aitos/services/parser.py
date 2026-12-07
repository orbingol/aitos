"""Parse the JSON-plus-narrative shape the prompts ask the model for.

``Analyzer`` calls ``ResponseParser`` after Ollama returns. The splitter finds
the first JSON object, and the text after it becomes the human-readable report
stored or printed with the score.
"""

from typing import Any

from aitos.utilities.json_extract import split_json_and_report


class ResponseParser:
    """Split a model response into a score object and a human-readable report."""

    def split(self, output: str) -> tuple[dict[str, Any], str]:
        """Return the score object and the narrative that follows it.

        Args:
            output: Raw model completion. Text before the first ``{`` is
                ignored.

        Returns:
            The parsed object and the cleaned narrative. The narrative may be
            empty.

        Raises:
            ValueError: The completion has no JSON object, the braces do not
                balance, the value is not a mapping, or it is not valid JSON.
                The message is ``JSON start not found in model output`` when
                ``{`` is missing, and ``Failed to parse JSON from model output``
                otherwise.
        """
        return split_json_and_report(output)
