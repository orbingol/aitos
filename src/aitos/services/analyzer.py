"""Call Ollama and split the model response into a score object and a narrative."""

from dataclasses import dataclass
from typing import Any

from aitos.gateways.ollama import OllamaClient
from aitos.services.errors import OllamaError
from aitos.services.parser import ResponseParser


@dataclass(frozen=True)
class AnalysisResult:
    """One completion: the score object, the narrative, and the raw text."""

    payload: dict[str, Any]
    human: str
    raw: str


class Analyzer:
    """Generate a completion and split it with the response parser."""

    def __init__(self, ollama: OllamaClient, parser: ResponseParser) -> None:
        self._ollama = ollama
        self._parser = parser

    async def run(self, model: str, prompt: str) -> AnalysisResult:
        """Return the parsed completion for ``model`` and ``prompt``.

        Raises ``OllamaError`` when generation fails or returns nothing.
        A response the parser cannot split still raises the parser's ``ValueError``.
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
