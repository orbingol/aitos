"""Ollama model routes against the fake gateway."""

import httpx
import pytest

from aitos.services.errors import ProviderOperationError
from tests._helpers.http import OLLAMA
from tests.fakes import FakeOllamaGateway

pytestmark = pytest.mark.unit


@pytest.mark.asyncio
async def test_ollama_routes(client: httpx.AsyncClient, fake_ollama: FakeOllamaGateway) -> None:
    tags = await client.get(f"{OLLAMA}/tags")
    assert tags.status_code == 200
    assert tags.json()["models"][0]["name"] == "gemma3:latest"
    assert tags.json()["models"][0]["details"]["family"] == "gemma"

    recommended = await client.get(f"{OLLAMA}/recommended-models")
    assert any(item["name"] == "gemma4:e4b" for item in recommended.json()["models"])
    assert all("mlx" not in item["name"] for item in recommended.json()["models"])

    missing = await client.post(f"{OLLAMA}/pull", json={"name": ""})
    assert missing.status_code == 400

    pulled = await client.post(f"{OLLAMA}/pull", json={"name": "gemma3:latest"})
    assert pulled.status_code == 200
    assert pulled.json()["success"] is True
    assert pulled.json()["status"] == "success"
    assert fake_ollama.pulled == ["gemma3:latest"]

    deleted = await client.request("DELETE", f"{OLLAMA}/delete", json={"name": "gemma3:latest"})
    assert deleted.status_code == 200
    assert deleted.json()["success"] is True
    assert fake_ollama.deleted == ["gemma3:latest"]


@pytest.mark.asyncio
async def test_ollama_tags_fill_a_missing_timestamp(client: httpx.AsyncClient, fake_ollama: FakeOllamaGateway) -> None:
    fake_ollama.models = [
        {
            "name": "gemma3:latest",
            "size": 123,
            "details": {"family": "gemma", "format": "gguf", "parameter_size": "4B", "parent_model": ""},
        }
    ]
    tags = await client.get(f"{OLLAMA}/tags")
    assert tags.status_code == 200
    assert tags.json()["models"][0]["modified_at"]


@pytest.mark.asyncio
async def test_ollama_list_and_catalog_failures_are_server_errors(
    client: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    container = client._transport.app.state.container  # type: ignore[attr-defined]

    async def list_failed() -> list[dict]:
        raise RuntimeError("down")

    monkeypatch.setattr(container.ollama, "list_models", list_failed)
    tags = await client.get(f"{OLLAMA}/tags")
    assert tags.status_code == 500
    assert tags.json()["error"] == "Failed to fetch models from Ollama"

    def catalog_failed() -> list[dict[str, str]]:
        raise RuntimeError("missing catalog")

    monkeypatch.setattr(container.catalog, "recommended", catalog_failed)
    recommended = await client.get(f"{OLLAMA}/recommended-models")
    assert recommended.status_code == 500
    assert recommended.json()["error"] == "Failed to load recommended models"


@pytest.mark.asyncio
async def test_ollama_pull_and_delete_failures(
    client: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    container = client._transport.app.state.container  # type: ignore[attr-defined]
    blank = await client.request("DELETE", f"{OLLAMA}/delete", json={"name": ""})
    assert blank.status_code == 400
    assert blank.json()["error"] == "Model name is required"

    async def refused(provider_id: str, name: str) -> str:
        raise ProviderOperationError(f"Provider {provider_id} cannot pull models")

    monkeypatch.setattr(container.providers, "pull", refused)
    monkeypatch.setattr(container.providers, "delete", refused)
    pulled = await client.post(f"{OLLAMA}/pull", json={"name": "gemma3:latest"})
    refused_delete = await client.request("DELETE", f"{OLLAMA}/delete", json={"name": "gemma3:latest"})
    assert pulled.status_code == 409
    assert refused_delete.status_code == 409

    async def failed(provider_id: str, name: str) -> str:
        raise RuntimeError("disk full")

    monkeypatch.setattr(container.providers, "pull", failed)
    monkeypatch.setattr(container.providers, "delete", failed)
    pulled = await client.post(f"{OLLAMA}/pull", json={"name": "gemma3:latest"})
    deleted = await client.request("DELETE", f"{OLLAMA}/delete", json={"name": "gemma3:latest"})
    assert pulled.status_code == 500
    assert "disk full" in pulled.json()["error"]
    assert deleted.status_code == 500
    assert "disk full" in deleted.json()["error"]
