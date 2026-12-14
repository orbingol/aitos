"""Ollama gateway model records include a remote flag."""

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any

import pytest

from aitos.gateways.llm import ProviderInfo
from aitos.gateways.ollama import OllamaGateway, _is_remote_name

pytestmark = pytest.mark.unit


class _FakeAsyncClient:
    """Stand-in for the Ollama async client used by the gateway."""

    def __init__(
        self,
        models: list[object] | None = None,
        *,
        generate_result: object | None = None,
        generate_error: Exception | None = None,
        pull_chunks: list[object] | None = None,
        pull_awaitable: bool = False,
        delete_error: Exception | None = None,
        list_error: Exception | None = None,
        closer: Any | None = None,
        inner_closer: Any | None = None,
    ) -> None:
        self._models = models or []
        self._generate_result = generate_result
        self._generate_error = generate_error
        self._pull_chunks = pull_chunks or []
        self._pull_awaitable = pull_awaitable
        self._delete_error = delete_error
        self._list_error = list_error
        self.deleted: list[str] = []
        self.closed = False
        self.last_generate: dict[str, object] | None = None
        if closer is not None:
            self.aclose = closer
        if inner_closer is not None:
            # Attribute assignment keeps the coroutine function unbound so
            # ``await closer()`` matches the real httpx client API.
            inner = type("_Inner", (), {})()
            inner.aclose = inner_closer
            self._client = inner

    async def list(self) -> dict[str, list[object]]:
        if self._list_error is not None:
            raise self._list_error
        return {"models": self._models}

    async def generate(
        self,
        *,
        model: str,
        prompt: str,
        stream: bool = False,
        options: dict[str, object] | None = None,
    ) -> object:
        self.last_generate = {
            "model": model,
            "prompt": prompt,
            "stream": stream,
            "options": options,
        }
        if self._generate_error is not None:
            raise self._generate_error
        return self._generate_result

    def pull(self, name: str, stream: bool = True) -> object:
        del name, stream

        async def _stream() -> AsyncIterator[object]:
            for chunk in self._pull_chunks:
                yield chunk

        if self._pull_awaitable:

            async def _awaitable() -> AsyncIterator[object]:
                return _stream()

            return _awaitable()
        return _stream()

    async def delete(self, name: str) -> None:
        if self._delete_error is not None:
            raise self._delete_error
        self.deleted.append(name)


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
        base_url="http://localhost:11434",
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


@pytest.mark.asyncio
async def test_generate_returns_completion_text() -> None:
    client = _FakeAsyncClient(generate_result={"response": "hello"})
    gateway = OllamaGateway("http://localhost:11434", client)

    assert await gateway.generate("gemma3", "hi") == "hello"
    assert client.last_generate == {
        "model": "gemma3",
        "prompt": "hi",
        "stream": False,
        "options": {"num_ctx": 16384},
    }


@pytest.mark.asyncio
async def test_generate_omits_num_ctx_when_disabled() -> None:
    client = _FakeAsyncClient(generate_result={"response": "hello"})
    gateway = OllamaGateway("http://localhost:11434", client, num_ctx=0)

    assert await gateway.generate("gemma3", "hi") == "hello"
    assert client.last_generate is not None
    assert client.last_generate["options"] is None


@pytest.mark.asyncio
async def test_generate_wraps_client_errors() -> None:
    client = _FakeAsyncClient(generate_error=RuntimeError("down"))
    gateway = OllamaGateway("http://localhost:11434", client)

    with pytest.raises(RuntimeError, match="Failed to run Ollama model"):
        await gateway.generate("gemma3", "hi")


@pytest.mark.asyncio
async def test_generate_rejects_an_empty_completion() -> None:
    client = _FakeAsyncClient(generate_result={"response": ""})
    gateway = OllamaGateway("http://localhost:11434", client)

    with pytest.raises(RuntimeError, match="No response received from Ollama"):
        await gateway.generate("gemma3", "hi")


@pytest.mark.asyncio
async def test_pull_returns_the_last_status_line() -> None:
    client = _FakeAsyncClient(
        pull_chunks=[
            {"status": "pulling"},
            {"status": ""},
            {"status": "success"},
        ]
    )
    gateway = OllamaGateway("http://localhost:11434", client)

    assert await gateway.pull("gemma3") == "success"


@pytest.mark.asyncio
async def test_pull_awaits_an_awaitable_stream() -> None:
    client = _FakeAsyncClient(
        pull_chunks=[{"status": "done"}],
        pull_awaitable=True,
    )
    gateway = OllamaGateway("http://localhost:11434", client)

    assert await gateway.pull("gemma3") == "done"


@pytest.mark.asyncio
async def test_delete_forwards_the_model_name() -> None:
    client = _FakeAsyncClient()
    gateway = OllamaGateway("http://localhost:11434", client)

    await gateway.delete("gemma3")

    assert client.deleted == ["gemma3"]


@pytest.mark.asyncio
async def test_healthy_is_true_when_list_models_returns() -> None:
    gateway = OllamaGateway("http://localhost:11434", _FakeAsyncClient([]))

    assert await gateway.healthy() is True


@pytest.mark.asyncio
async def test_healthy_is_false_when_list_models_raises() -> None:
    client = _FakeAsyncClient(list_error=RuntimeError("down"))
    gateway = OllamaGateway("http://localhost:11434", client)

    assert await gateway.healthy() is False


@pytest.mark.asyncio
async def test_aclose_uses_the_client_aclose() -> None:
    closed: list[str] = []

    async def closer() -> None:
        closed.append("client")

    gateway = OllamaGateway(
        "http://localhost:11434",
        _FakeAsyncClient(closer=closer),
    )

    await gateway.aclose()

    assert closed == ["client"]


@pytest.mark.asyncio
async def test_aclose_falls_back_to_the_inner_http_client() -> None:
    closed: list[str] = []

    async def closer() -> None:
        closed.append("inner")

    gateway = OllamaGateway(
        "http://localhost:11434",
        _FakeAsyncClient(inner_closer=closer),
    )

    await gateway.aclose()

    assert closed == ["inner"]


@pytest.mark.asyncio
async def test_aclose_is_a_no_op_without_closers() -> None:
    gateway = OllamaGateway("http://localhost:11434", _FakeAsyncClient([]))

    await gateway.aclose()


def test_non_string_model_names_are_not_remote() -> None:
    assert _is_remote_name(None) is False
    assert _is_remote_name(12) is False
