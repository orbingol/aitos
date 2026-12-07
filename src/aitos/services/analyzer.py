"""Call a model and split the response into a score object and a narrative.

``AnalysisService`` uses this on the web analyze and reanalyze routes. The CLI
analyze command calls it after the prompt has been rendered. ``run`` uses the
Ollama client from the constructor unless the caller passes another provider.
The raw completion is kept alongside the parsed object and the narrative.
"""

from dataclasses import dataclass
from typing import Any

from aitos.gateways.llm import LLMProvider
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

    async def run(self, model: str, prompt: str, *, client: LLMProvider | None = None) -> AnalysisResult:
        """Return the parsed completion for ``model`` and ``prompt``.

        Args:
            model: Model id to run.
            prompt: Fully rendered prompt.
            client: Provider that generates the completion. ``None`` uses the
                Ollama client passed to the constructor.

        Returns:
            The score object, the narrative, and the raw completion.

        Raises:
            OllamaError: Generation failed or returned nothing.
            ValueError: The parser could not split the response.
        """
        generator = self._ollama if client is None else client
        try:
            raw = await generator.generate(model, prompt)
        except OllamaError:
            raise
        except Exception as exc:
            message = str(exc).strip() or "Failed to run Ollama model"
            raise OllamaError(message) from exc
        if not raw or not raw.strip():
            raise OllamaError("No response received from Ollama")
        payload, human = self._parser.split(raw)
        return AnalysisResult(payload=payload, human=human, raw=raw)
