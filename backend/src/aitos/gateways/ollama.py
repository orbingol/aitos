"""Ollama client used by analysis and model management."""

import inspect
import logging
from datetime import datetime
from typing import Any, Protocol

from ollama import AsyncClient

logger = logging.getLogger(__name__)


class OllamaClient(Protocol):
    """Operations the rest of the app needs from Ollama."""

    async def generate(self, model: str, prompt: str) -> str: ...

    async def list_models(self) -> list[dict[str, Any]]: ...

    async def pull(self, name: str) -> str: ...

    async def delete(self, name: str) -> None: ...

    async def healthy(self) -> bool: ...

    async def aclose(self) -> None: ...


class OllamaGateway:
    """Wraps ``ollama.AsyncClient`` and maps its model objects onto the API shape."""

    def __init__(self, base_url: str, client: AsyncClient | None = None) -> None:
        self.base_url = base_url
        self._client = client or AsyncClient(host=base_url)

    async def generate(self, model: str, prompt: str) -> str:
        logger.info("Running Ollama model %s (%s characters)", model, len(prompt))
        try:
            data = await self._client.generate(model=model, prompt=prompt, stream=False)
        except Exception as exc:
            raise RuntimeError(f"Failed to run Ollama model: {exc}") from exc
        response = _read(data, "response")
        if not response:
            raise RuntimeError("No response received from Ollama")
        return str(response)

    async def list_models(self) -> list[dict[str, Any]]:
        data = await self._client.list()
        models = _read(data, "models") or []
        return [_map_model(model) for model in models]

    async def pull(self, name: str) -> str:
        logger.info("Pulling Ollama model %s", name)
        last_status = ""
        stream = self._client.pull(name, stream=True)
        if inspect.isawaitable(stream):
            stream = await stream
        async for progress in stream:
            status = _read(progress, "status")
            if status:
                last_status = str(status)
                logger.info("Model %s pull status: %s", name, last_status)
        return last_status

    async def delete(self, name: str) -> None:
        await self._client.delete(name)

    async def healthy(self) -> bool:
        try:
            await self.list_models()
        except Exception:
            return False
        return True

    async def aclose(self) -> None:
        closer = getattr(self._client, "aclose", None)
        if closer is None:
            inner = getattr(self._client, "_client", None)
            closer = getattr(inner, "aclose", None)
        if closer is not None:
            await closer()


def _read(value: Any, name: str) -> Any:
    if isinstance(value, dict):
        return value.get(name)
    return getattr(value, name, None)


def _map_model(model: Any) -> dict[str, Any]:
    details = _read(model, "details")
    modified_at = _read(model, "modified_at")
    if isinstance(modified_at, datetime):
        modified_at = modified_at.isoformat()
    return {
        "name": _read(model, "model") or _read(model, "name") or "",
        "size": _read(model, "size") or 0,
        "modified_at": modified_at,
        "details": {
            "family": _read(details, "family") or "",
            "format": _read(details, "format") or "",
            "parameter_size": _read(details, "parameter_size") or "",
            "parent_model": _read(details, "parent_model") or "",
        },
    }
