"""Ollama client used by analysis and model management.

Analysis and CV building send a prompt through ``generate`` and keep the
completion text. The model routes list, pull, and delete installed models.
Health checks call ``healthy``. The client talks to Ollama over HTTP and does
not read the database or the uploaded files. ``OllamaGateway`` is the local
provider: the daemon is local. A model is remote when its tag is ``cloud``
or ends with ``-cloud``, as in ``gemma3:cloud`` or ``gpt-oss:120b-cloud``.
"""

import inspect
import logging
from datetime import datetime
from typing import Any, Protocol

from ollama import AsyncClient

from aitos.gateways.llm import ProviderInfo

logger = logging.getLogger(__name__)


class OllamaClient(Protocol):
    """Operations the rest of the app needs from Ollama.

    Analysis and CV building call ``generate``. The model routes call
    ``list_models``, ``pull``, and ``delete``. Health checks call ``healthy``.
    ``OllamaGateway`` is the client the application constructs.
    """

    async def generate(self, model: str, prompt: str) -> str:
        """Return the completion text for ``prompt`` on ``model``.

        Args:
            model: Name of the model to run.
            prompt: Text sent to the model.

        Returns:
            The completion text.
        """
        ...

    async def list_models(self) -> list[dict[str, Any]]:
        """Return the models installed on the server.

        Each entry includes ``remote``. That flag is true when the tag is
        ``cloud`` or ends with ``-cloud``.

        Returns:
            The installed models.
        """
        ...

    async def pull(self, name: str) -> str:
        """Download ``name`` and return the last status line.

        Args:
            name: Model name to install.

        Returns:
            The last status reported while downloading.
        """
        ...

    async def delete(self, name: str) -> None:
        """Delete ``name`` from the server.

        Args:
            name: Model name to delete.
        """
        ...

    async def healthy(self) -> bool:
        """Report whether Ollama can answer a request.

        Returns:
            True when the server is usable.
        """
        ...

    async def aclose(self) -> None:
        """Close the underlying HTTP client."""
        ...


class OllamaGateway:
    """Wraps ``ollama.AsyncClient`` and maps its model objects onto the API shape.

    This gateway implements the language-model provider and model-manager
    contracts. ``info`` describes a local daemon that can pull and delete
    models. A tag of ``cloud``, or a tag that ends with ``-cloud``, is remote.

    Args:
        base_url: Ollama server, for example ``http://localhost:11434``.
        client: Open client to use. When omitted, one is opened for
            ``base_url``.
        timeout: How long one request may run, in seconds, when this gateway
            opens the client. Passed through to ``ollama.AsyncClient``.
            Ignored when ``client`` is passed. Defaults to 600.
        num_ctx: Context window for ``generate`` ``options.num_ctx``. When
            ``None`` or ``0``, the option is omitted so the server default
            applies. Defaults to ``16384``.
    """

    def __init__(
        self,
        base_url: str,
        client: AsyncClient | None = None,
        *,
        timeout: float = 600,
        num_ctx: int | None = 16384,
    ) -> None:
        self.base_url = base_url
        self._client = client or AsyncClient(host=base_url, timeout=timeout)
        self._num_ctx = num_ctx
        self.info = ProviderInfo(
            id="ollama",
            label="Ollama",
            kind="ollama",
            remote=False,
            can_pull=True,
            can_delete=True,
            base_url=base_url,
        )

    async def generate(self, model: str, prompt: str) -> str:
        """Return the completion text for ``prompt`` on ``model``.

        Args:
            model: Name of the model to run.
            prompt: Text sent to the model.

        Returns:
            The completion text.

        Raises:
            RuntimeError: The model call failed, or the completion text was
                empty.
        """
        logger.info("Running Ollama model %s (%s characters)", model, len(prompt))
        options: dict[str, Any] = {}
        if self._num_ctx:
            options["num_ctx"] = self._num_ctx
        try:
            data = await self._client.generate(
                model=model,
                prompt=prompt,
                stream=False,
                **({"options": options} if options else {}),
            )
        except Exception as exc:
            raise RuntimeError(f"Failed to run Ollama model: {exc}") from exc
        response = _read(data, "response")
        if not response:
            raise RuntimeError("No response received from Ollama")
        return str(response)

    async def list_models(self) -> list[dict[str, Any]]:
        """Return the models installed on the server.

        Each entry has ``name``, ``size``, ``modified_at``, ``remote``, and
        ``details``. ``remote`` is true when the tag is ``cloud`` or ends with
        ``-cloud``. ``details`` holds ``family``, ``format``,
        ``parameter_size``, and ``parent_model``. A datetime ``modified_at``
        becomes an ISO 8601 string. Missing text becomes an empty string,
        and a missing size becomes ``0``.

        Returns:
            The mapped models, or an empty list when the server has none.
        """
        data = await self._client.list()
        models = _read(data, "models") or []
        return [_map_model(model) for model in models]

    async def pull(self, name: str) -> str:
        """Download ``name`` and return the last status line.

        Args:
            name: Model name to install.

        Returns:
            The last status reported while downloading. Empty when the server
            sends none.
        """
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
        """Delete ``name`` from the server.

        Args:
            name: Model name to delete.
        """
        await self._client.delete(name)

    async def healthy(self) -> bool:
        """Report whether a model listing succeeded.

        Returns:
            True when ``list_models`` returns. False when it raises.
        """
        try:
            await self.list_models()
        except Exception:
            return False
        return True

    async def aclose(self) -> None:
        """Close the Ollama HTTP client.

        Uses ``aclose`` on the client when it exists, otherwise on the inner
        HTTP client. Does nothing when neither method exists.
        """
        closer = getattr(self._client, "aclose", None)
        if closer is None:
            inner = getattr(self._client, "_client", None)
            closer = getattr(inner, "aclose", None)
        if closer is not None:
            await closer()


def _read(value: Any, name: str) -> Any:
    """Read one field from a client response.

    Args:
        value: Response object or mapping from the Ollama client.
        name: Field to read.

    Returns:
        The field value, or ``None`` when the field is missing.
    """
    if isinstance(value, dict):
        return value.get(name)
    return getattr(value, name, None)


def _is_remote_name(name: object) -> bool:
    """Return whether an Ollama model name is a cloud tag.

    The tag is the part after the last colon, or the whole name when there
    is no colon. ``gemma3:cloud`` and ``gpt-oss:120b-cloud`` are remote.
    ``gemma3:latest`` and ``other-cloud:latest`` are not. ``remote_host`` is
    not consulted.

    Args:
        name: Model name from the client. A non-string is not remote.

    Returns:
        True when the tag is ``cloud`` or ends with ``-cloud``.
    """
    if not isinstance(name, str):
        return False
    tag = name.rsplit(":", 1)[-1]
    return tag == "cloud" or tag.endswith("-cloud")


def _map_model(model: Any) -> dict[str, Any]:
    """Map one Ollama model record onto the API shape.

    Args:
        model: Model record returned by the client.

    Returns:
        ``name``, ``size``, ``modified_at``, ``remote``, and ``details``.
        ``remote`` is true when the tag is ``cloud`` or ends with ``-cloud``.
        Missing text becomes an empty string, and a missing size becomes ``0``.
    """
    details = _read(model, "details")
    modified_at = _read(model, "modified_at")
    if isinstance(modified_at, datetime):
        modified_at = modified_at.isoformat()
    name = _read(model, "model") or _read(model, "name") or ""
    return {
        "name": name,
        "size": _read(model, "size") or 0,
        "modified_at": modified_at,
        "remote": _is_remote_name(name),
        "details": {
            "family": _read(details, "family") or "",
            "format": _read(details, "format") or "",
            "parameter_size": _read(details, "parameter_size") or "",
            "parent_model": _read(details, "parent_model") or "",
        },
    }
