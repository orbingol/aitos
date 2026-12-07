"""Provider registry: defaults, delegation, and operations a provider cannot do."""

import json
from pathlib import Path

import pytest

from aitos.api.errors import ErrorHandlers
from aitos.config import Settings
from aitos.services.errors import ProviderOperationError, UnknownProviderError
from aitos.services.providers import build_registry
from tests.fakes import FakeOllamaGateway

pytestmark = pytest.mark.unit

_SECRET = "sk-live-test-6f3a9c"
_OPENAI_URL = "http://127.0.0.1:9/v1"


@pytest.mark.asyncio
async def test_registry_ollama_delegates_to_the_injected_client() -> None:
    fake = FakeOllamaGateway()
    registry = build_registry(Settings(openai_compat_url=""), fake)
    try:
        assert [provider.info.id for provider in registry.all()] == ["ollama"]
        assert registry.default is registry.get("ollama")
        info = registry.default.info
        assert info.id == "ollama"
        assert info.label == "Ollama"
        assert info.kind == "ollama"
        assert info.remote is False
        assert info.can_pull is True
        assert info.can_delete is True

        await registry.pull("ollama", "gemma3:latest")
        await registry.delete("ollama", "gemma3:latest")
        await registry.default.generate("gemma3:latest", "prompt")
        assert fake.pulled == ["gemma3:latest"]
        assert fake.deleted == ["gemma3:latest"]
        assert fake.generated == [("gemma3:latest", "prompt")]
        with pytest.raises(UnknownProviderError):
            registry.get("missing")
        with pytest.raises(UnknownProviderError):
            await registry.pull("missing", "gemma3:latest")
        with pytest.raises(UnknownProviderError):
            await registry.delete("missing", "gemma3:latest")
    finally:
        await registry.default.aclose()


@pytest.mark.asyncio
async def test_openai_compatible_cannot_pull_or_delete(tmp_path: Path) -> None:
    key_path = tmp_path / "openai.key"
    key_path.write_text(_SECRET + "\n")
    fake = FakeOllamaGateway()
    registry = build_registry(
        Settings(
            openai_compat_url=_OPENAI_URL,
            openai_compat_api_key_file=str(key_path),
            llm_timeout_s=0.2,
        ),
        fake,
    )
    try:
        assert [provider.info.id for provider in registry.all()] == ["ollama", "openai-compatible"]
        compat = registry.get("openai-compatible")
        assert compat.info.can_pull is False
        assert compat.info.can_delete is False
        assert compat.info.remote is True
        assert compat.info.label == "OpenAI-compatible"
        rendered = f"{compat.info.id} {compat.info.label} {compat.info.kind}"
        assert _SECRET not in rendered
        assert _OPENAI_URL not in rendered
        assert "127.0.0.1" not in rendered
        with pytest.raises(ProviderOperationError, match="cannot pull"):
            await registry.pull("openai-compatible", "llama3")
        with pytest.raises(ProviderOperationError, match="cannot delete"):
            await registry.delete("openai-compatible", "llama3")
    finally:
        for provider in registry.all():
            await provider.aclose()


@pytest.mark.asyncio
async def test_provider_operation_error_is_http_409() -> None:
    response = await ErrorHandlers().provider_operation(
        None,
        ProviderOperationError("Provider openai-compatible cannot pull models"),
    )
    assert response.status_code == 409
    assert json.loads(response.body) == {"error": "Provider openai-compatible cannot pull models"}
