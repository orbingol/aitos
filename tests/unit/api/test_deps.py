"""Request dependencies for the service container and a database session."""

from types import SimpleNamespace

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from aitos.api.deps import get_container, get_session

pytestmark = pytest.mark.unit


@pytest.mark.asyncio
async def test_dependencies_return_the_container_and_a_session(client: httpx.AsyncClient) -> None:
    app = client._transport.app  # type: ignore[attr-defined]
    request = SimpleNamespace(app=app)
    assert get_container(request) is app.state.container

    generator = get_session(request)
    session = await anext(generator)
    assert isinstance(session, AsyncSession)
    await generator.aclose()
