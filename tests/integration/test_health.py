"""Health check against the services the process is configured to use."""

import httpx
import pytest

pytestmark = pytest.mark.integration


@pytest.mark.asyncio
async def test_health_returns_dependency_flags(client: httpx.AsyncClient) -> None:
    response = await client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert "database" in body
    assert "tika" in body
    assert "ollama" in body


@pytest.mark.asyncio
async def test_database_is_connected(client: httpx.AsyncClient) -> None:
    response = await client.get("/health")
    assert response.json()["database"] is True
