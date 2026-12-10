"""Health route against the in-process app."""

import httpx
import pytest

from tests._helpers.http import HEALTH

pytestmark = pytest.mark.unit


class _Closed:
    """Async context manager whose enter raises."""

    async def __aenter__(self) -> None:
        raise RuntimeError("database down")

    async def __aexit__(self, *args: object) -> None:
        return None


@pytest.mark.asyncio
async def test_health_reports_every_dependency(client: httpx.AsyncClient) -> None:
    response = await client.get(HEALTH)
    assert response.status_code == 200
    assert response.json() == {
        "database": True,
        "tika": True,
        "ollama": True,
        "providers": {"ollama": True},
    }


@pytest.mark.asyncio
async def test_health_stays_up_when_the_database_probe_fails(
    client: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    database = client._transport.app.state.container.database  # type: ignore[attr-defined]

    monkeypatch.setattr(database, "session_scope", lambda: _Closed())
    response = await client.get(HEALTH)
    assert response.status_code == 200
    assert response.json()["database"] is False
    assert response.json()["tika"] is True
    assert response.json()["ollama"] is True


@pytest.mark.asyncio
async def test_health_reports_a_provider_probe_that_raises(
    client: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ollama = client._transport.app.state.container.ollama  # type: ignore[attr-defined]

    async def broken() -> bool:
        raise RuntimeError("ollama down")

    monkeypatch.setattr(ollama, "healthy", broken)
    response = await client.get(HEALTH)
    assert response.status_code == 200
    body = response.json()
    assert body["ollama"] is False
    assert body["providers"]["ollama"] is False
    assert body["database"] is True
    assert body["tika"] is True
