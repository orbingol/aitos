"""Ollama gateway model records include a remote flag."""

from datetime import UTC, datetime

import pytest

from aitos.gateways.llm import ProviderInfo
from aitos.gateways.ollama import OllamaGateway

pytestmark = pytest.mark.unit


class _FakeAsyncClient:
    """Stand-in whose ``list`` returns the models it was given."""

    def __init__(self, models: list[object]) -> None:
        self._models = models

    async def list(self) -> dict[str, list[object]]:
        return {"models": self._models}


class _Model:
    """Attribute-style model record, as the Ollama client returns."""

    def __init__(self, model: str, size: int) -> None:
        self.model = model
        self.size = size
        self.modified_at = None
        self.details = None
        self.remote_host = "https://ollama.com"


def test_info_describes_the_local_daemon() -> None:
    gateway = OllamaGateway("http://localhost:11434", _FakeAsyncClient([]))

    assert gateway.info == ProviderInfo(
        id="ollama",
        label="Ollama",
        kind="ollama",
        remote=False,
        can_pull=True,
        can_delete=True,
    )


@pytest.mark.asyncio
async def test_cloud_suffix_marks_the_model_remote() -> None:
    client = _FakeAsyncClient(
        [
            {
                "model": "gemma3:latest",
                "size": 10,
                "modified_at": datetime(2026, 4, 10, tzinfo=UTC),
                "remote_host": "https://ollama.com",
            },
            {"name": "other-cloud:latest", "size": 30},
            _Model("kimi-k2:1t-cloud", 20),
            {"model": "foo-cloud", "name": "ignored", "size": 40},
            {"model": "gemma3:cloud", "name": "gemma3:cloud", "remote_host": "ollama.com"},
        ]
    )
    gateway = OllamaGateway("http://localhost:11434", client)

    listed = await gateway.list_models()

    assert listed[0]["name"] == "gemma3:latest"
    assert listed[0]["remote"] is False
    assert listed[0]["size"] == 10
    assert listed[0]["modified_at"] == "2026-04-10T00:00:00+00:00"
    assert listed[0]["details"]["family"] == ""
    assert listed[1]["name"] == "other-cloud:latest"
    assert listed[1]["remote"] is False
    assert listed[2]["name"] == "kimi-k2:1t-cloud"
    assert listed[2]["remote"] is True
    assert listed[2]["size"] == 20
    assert listed[3]["name"] == "foo-cloud"
    assert listed[3]["remote"] is True
    assert listed[4]["name"] == "gemma3:cloud"
    assert listed[4]["remote"] is True


def test_timeout_is_forwarded_when_the_gateway_opens_the_client(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, object] = {}

    class _CapturingClient:
        def __init__(self, host: str | None = None, **kwargs: object) -> None:
            captured["host"] = host
            captured["timeout"] = kwargs.get("timeout")

    monkeypatch.setattr("aitos.gateways.ollama.AsyncClient", _CapturingClient)

    OllamaGateway("http://localhost:11434")
    assert captured == {"host": "http://localhost:11434", "timeout": 600}

    OllamaGateway("http://localhost:11434", timeout=12)
    assert captured["timeout"] == 12

    captured.clear()
    supplied = _FakeAsyncClient([])
    gateway = OllamaGateway("http://localhost:11434", supplied, timeout=3)
    assert gateway._client is supplied
    assert captured == {}
