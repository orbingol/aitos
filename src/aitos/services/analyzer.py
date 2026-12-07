"""Call Ollama and split the model response into a score object and a narrative.

``AnalysisService`` uses this on the web analyze and reanalyze routes. The CLI
analyze command calls it after the prompt has been rendered. The raw
completion is kept alongside the parsed object and the narrative.
"""

from dataclasses import dataclass
from typing import Any

from aitos.gateways.ollama import OllamaClient
from aitos.services.errors import OllamaError
from aitos.services.parser import ResponseParser


@dataclass(frozen=True)
class AnalysisResult:
    """One completion: the score object, the narrative, and the raw text.

    Args:
        payload: JSON object from the start of the completion.
        human: Narrative that followed that object, with fences and stray
            markup removed.
        raw: Completion text before it was split.
    """

    payload: dict[str, Any]
    human: str
    raw: str


class Analyzer:
    """Generate a completion and split it with the response parser.

    Args:
        ollama: Client that runs the model.
        parser: Splitter for the completion text.
    """

    def __init__(self, ollama: OllamaClient, parser: ResponseParser) -> None:
        self._ollama = ollama
        self._parser = parser

    async def run(self, model: str, prompt: str) -> AnalysisResult:
        """Return the parsed completion for ``model`` and ``prompt``.

        Args:
            model: Ollama model id to run.
            prompt: Fully rendered prompt.

        Returns:
            The score object, the narrative, and the raw completion.

        Raises:
            OllamaError: Generation failed or returned nothing.
            ValueError: The parser could not split the response.
        """
        try:
            raw = await self._ollama.generate(model, prompt)
        except OllamaError:
            raise
        except Exception as exc:
            message = str(exc).strip() or "Failed to run Ollama model"
            raise OllamaError(message) from exc
        if not raw or not raw.strip():
            raise OllamaError("No response received from Ollama")
        payload, human = self._parser.split(raw)
        return AnalysisResult(payload=payload, human=human, raw=raw)
