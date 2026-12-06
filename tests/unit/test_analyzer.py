"""Analyzer splits a model response and rejects an empty generation."""

import pytest

from aitos.services.analyzer import AnalysisResult, Analyzer
from aitos.services.errors import OllamaError
from aitos.services.parser import ResponseParser
from tests.fakes import SAMPLE_ANALYSIS, FakeOllamaGateway

pytestmark = pytest.mark.unit


class _EmptyOllamaGateway:
    """Stand-in that returns blank text."""

    def __init__(self, response: str) -> None:
        self._response = response

    async def generate(self, model: str, prompt: str) -> str:
        return self._response


class _FailingOllamaGateway:
    """Stand-in whose generation raises."""

    async def generate(self, model: str, prompt: str) -> str:
        raise RuntimeError("connection refused")


@pytest.mark.asyncio
async def test_analyzer_splits_payload_and_human() -> None:
    gateway = FakeOllamaGateway()
    result = await Analyzer(gateway, ResponseParser()).run("gemma3:latest", "score this resume")

    assert isinstance(result, AnalysisResult)
    assert result.payload == SAMPLE_ANALYSIS
    assert result.human == "- Parsing clarity: the resume is readable."
    assert result.payload["summary"] not in result.human
    assert result.human in result.raw
    assert result.payload["summary"] in result.raw
    assert gateway.generated == [("gemma3:latest", "score this resume")]


@pytest.mark.asyncio
@pytest.mark.parametrize("response", ["", " \n\t"])
async def test_empty_response_raises_ollama_error(response: str) -> None:
    analyzer = Analyzer(_EmptyOllamaGateway(response), ResponseParser())

    with pytest.raises(OllamaError, match="No response received from Ollama"):
        await analyzer.run("gemma3:latest", "score this resume")


@pytest.mark.asyncio
async def test_generation_failure_raises_ollama_error() -> None:
    analyzer = Analyzer(_FailingOllamaGateway(), ResponseParser())

    with pytest.raises(OllamaError, match="connection refused") as caught:
        await analyzer.run("gemma3:latest", "score this resume")

    assert isinstance(caught.value.__cause__, RuntimeError)
