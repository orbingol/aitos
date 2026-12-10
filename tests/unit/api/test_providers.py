"""Provider routes. Responses name the provider and never include a key or a URL."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
import pytest
import respx

from aitos.app import AitosApplication
from aitos.config import Settings
from aitos.gateways.openai_compat import OpenAICompatGateway
from tests._helpers.http import PROVIDERS
from tests.fakes import FakeOllamaGateway

_ROOT = Path(__file__).resolve().parents[3]
_SECRET = "sk-live-test-6f3a9c"
_OPENAI_URL = "http://127.0.0.1:9/v1"

pytestmark = pytest.mark.unit


@pytest.mark.asyncio
async def test_provider_list_names_ollama_without_its_url(client: httpx.AsyncClient) -> None:
    response = await client.get(PROVIDERS)
    assert response.status_code == 200
    assert response.json() == {
        "providers": [
            {
                "id": "ollama",
                "label": "Ollama",
                "kind": "ollama",
                "remote": False,
                "canPull": True,
                "canDelete": True,
                "healthy": True,
            }
        ]
    }
    assert "http://" not in response.text
    assert "ollama.test" not in response.text


@pytest.mark.asyncio
async def test_ollama_provider_lists_its_models(client: httpx.AsyncClient) -> None:
    response = await client.get(f"{PROVIDERS}/ollama/models")
    assert response.status_code == 200
    model = response.json()["models"][0]
    assert model["name"] == "gemma3:latest"
    assert model["remote"] is False
    assert model["size"] == 123
    assert "http://" not in response.text


@pytest.mark.asyncio
async def test_unknown_provider_models_are_not_found(client: httpx.AsyncClient) -> None:
    response = await client.get(f"{PROVIDERS}/missing/models")
    assert response.status_code == 404
    assert response.json()["error"] == "Provider not found"


@pytest.mark.asyncio
async def test_provider_pull_and_delete_use_the_registry(client: httpx.AsyncClient, fake_ollama: FakeOllamaGateway) -> None:
    pulled = await client.post(f"{PROVIDERS}/ollama/pull", json={"name": "gemma3:latest"})
    assert pulled.status_code == 200
    assert pulled.json()["success"] is True
    assert pulled.json()["status"] == "success"
    assert fake_ollama.pulled == ["gemma3:latest"]

    deleted = await client.request("DELETE", f"{PROVIDERS}/ollama/delete", json={"name": "gemma3:latest"})
    assert deleted.status_code == 200
    assert deleted.json()["success"] is True
    assert fake_ollama.deleted == ["gemma3:latest"]

    missing = await client.post(f"{PROVIDERS}/missing/pull", json={"name": "gemma3:latest"})
    assert missing.status_code == 404
    assert missing.json()["error"] == "Provider not found"
    blank = await client.post(f"{PROVIDERS}/ollama/pull", json={"name": ""})
    assert blank.status_code == 400


@pytest.mark.asyncio
async def test_provider_model_flags_and_failures(client: httpx.AsyncClient, fake_ollama: FakeOllamaGateway, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_ollama.models = [
        {"name": "gemma3:cloud", "size": "big"},
        {"name": "gemma3:latest-cloud"},
        {"name": "local", "remote": False, "size": 4, "modified_at": "2026-04-10T00:00:00Z"},
    ]
    listed = await client.get(f"{PROVIDERS}/ollama/models")
    assert listed.status_code == 200
    models = listed.json()["models"]
    assert models[0]["remote"] is True
    assert models[0]["size"] is None
    assert models[1]["remote"] is True
    assert models[2]["remote"] is False
    assert models[2]["size"] == 4

    container = client._transport.app.state.container  # type: ignore[attr-defined]

    async def down() -> bool:
        raise RuntimeError("probe failed")

    monkeypatch.setattr(fake_ollama, "healthy", down)
    providers = await client.get(PROVIDERS)
    assert providers.json()["providers"][0]["healthy"] is False

    async def list_failed() -> list[dict]:
        raise RuntimeError("list failed")

    monkeypatch.setattr(fake_ollama, "list_models", list_failed)
    failed = await client.get(f"{PROVIDERS}/ollama/models")
    assert failed.status_code == 500
    assert failed.json()["error"] == "Failed to fetch models from ollama"
    assert "ollama.test" not in failed.text

    async def install_failed(provider_id: str, name: str) -> str:
        raise RuntimeError("install failed")

    blank_delete = await client.request("DELETE", f"{PROVIDERS}/ollama/delete", json={"name": ""})
    missing_delete = await client.request("DELETE", f"{PROVIDERS}/missing/delete", json={"name": "gemma3:latest"})
    monkeypatch.setattr(container.providers, "pull", install_failed)
    monkeypatch.setattr(container.providers, "delete", install_failed)
    pulled = await client.post(f"{PROVIDERS}/ollama/pull", json={"name": "gemma3:latest"})
    deleted = await client.request("DELETE", f"{PROVIDERS}/ollama/delete", json={"name": "gemma3:latest"})
    assert pulled.status_code == 500
    assert "install failed" in pulled.json()["error"]
    assert deleted.status_code == 500
    assert blank_delete.status_code == 400
    assert missing_delete.status_code == 404
    assert missing_delete.json()["error"] == "Provider not found"


class _UnhealthyOpenAI(OpenAICompatGateway):
    """OpenAI-compatible gateway whose health probe does not call the network."""

    async def healthy(self) -> bool:
        return False


def _provider_settings(
    database_url: str,
    tmp_path: Path,
    *,
    openai_compat_url: str,
    openai_compat_api_key_file: str,
) -> Settings:
    return Settings(
        database_url=database_url,
        uploads_dir=str(tmp_path / "uploads"),
        tika_enable=True,
        tika_url="http://tika.test",
        tika_timeout_ms=1000,
        ollama_url="http://ollama.test",
        openai_compat_url=openai_compat_url,
        openai_compat_api_key_file=openai_compat_api_key_file,
        llm_timeout_s=0.2,
        prompts_dir=str(_ROOT / "src" / "aitos" / "prompts"),
        openapi_path=str(_ROOT / "contracts" / "openapi.yaml"),
    )


@asynccontextmanager
async def _http_client(
    settings: Settings,
    fake_ollama: FakeOllamaGateway,
) -> AsyncIterator[httpx.AsyncClient]:
    app = AitosApplication(settings, ollama=fake_ollama).build()
    assert app.state.container.ollama is fake_ollama
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
            yield http


@pytest.mark.asyncio
async def test_provider_json_hides_secrets_and_optional_failure_keeps_health(
    migrated_database_url: str,
    tmp_path: Path,
    fake_ollama: FakeOllamaGateway,
    tika_mock: respx.MockRouter,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    key_path = tmp_path / "openai.key"
    key_path.write_text(_SECRET + "\n")
    monkeypatch.setattr("aitos.services.providers.OpenAICompatGateway", _UnhealthyOpenAI)
    settings = _provider_settings(
        migrated_database_url,
        tmp_path,
        openai_compat_url=_OPENAI_URL,
        openai_compat_api_key_file=str(key_path),
    )
    async with _http_client(settings, fake_ollama) as http:
        listed = await http.get(PROVIDERS)
        health = await http.get("/health")
        refused = await http.post(f"{PROVIDERS}/openai-compatible/pull", json={"name": "llama3"})
        removed = await http.request(
            "DELETE",
            f"{PROVIDERS}/openai-compatible/delete",
            json={"name": "llama3"},
        )

    assert listed.status_code == 200
    assert _SECRET not in listed.text
    assert _OPENAI_URL not in listed.text
    assert "127.0.0.1" not in listed.text
    assert "ollama.test" not in listed.text
    providers = listed.json()["providers"]
    assert [item["id"] for item in providers] == ["ollama", "openai-compatible"]
    compat = providers[1]
    assert compat["label"] == "OpenAI-compatible"
    assert compat["kind"] == "openai-compatible"
    assert compat["remote"] is True
    assert compat["canPull"] is False
    assert compat["canDelete"] is False
    assert compat["healthy"] is False

    assert health.status_code == 200
    body = health.json()
    assert body["database"] is True
    assert body["tika"] is True
    assert body["ollama"] is True
    assert body["providers"]["ollama"] is True
    assert body["providers"]["openai-compatible"] is False
    assert _SECRET not in health.text
    assert _OPENAI_URL not in health.text
    assert tika_mock is not None

    assert refused.status_code == 409
    assert refused.json()["error"] == "Provider openai-compatible cannot pull models"
    assert _SECRET not in refused.text
    assert _OPENAI_URL not in refused.text

    assert removed.status_code == 409
    assert removed.json()["error"] == "Provider openai-compatible cannot delete models"
    assert _SECRET not in removed.text
    assert _OPENAI_URL not in removed.text
