"""OpenAI-compatible chat client.

``OpenAICompatGateway`` lists models with ``GET /v1/models`` and completes
a prompt with a non-streaming ``POST /v1/chat/completions``. The request
body is the model, one user message, and ``stream`` set to false. A bearer
token is sent only when an API key is configured. Failures raise
``RuntimeError`` and omit the key from the message and from logs.
"""

import logging
from typing import Any

import httpx
from pydantic import SecretStr

from aitos.gateways.llm import ProviderInfo

logger = logging.getLogger(__name__)

_MODELS_PATH = "/v1/models"
_CHAT_PATH = "/v1/chat/completions"


class OpenAICompatGateway:
    """Call an OpenAI-compatible ``/v1/chat/completions`` endpoint.

    The gateway cannot pull or delete models. ``info.remote`` follows the
    constructor. Every model returned by ``list_models`` uses that same flag.
    A trailing slash on ``base_url`` is removed before requests are built.

    Args:
        base_url: Server origin, for example ``http://localhost:1234``.
            Requests use ``{base_url}/v1/models`` and
            ``{base_url}/v1/chat/completions``.
        label: Text stored on ``info``. Defaults to ``OpenAI-compatible``.
        remote: True when this server runs outside the machine. Defaults to
            true.
        api_key: Bearer token. Omitted from the request when missing or blank
            after stripping. The value is never logged.
        timeout: How long one request may run, in seconds, when this gateway
            opens the client. Ignored when ``client`` is passed. Defaults to
            600.
        client: HTTP client to use. When omitted, one is opened for this
            instance and closed by ``aclose``.
    """

    def __init__(
        self,
        base_url: str,
        *,
        label: str = "OpenAI-compatible",
        remote: bool = True,
        api_key: SecretStr | None = None,
        timeout: float = 600,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._owns_client = client is None
        self._client = client or httpx.AsyncClient(timeout=timeout)
        self.info = ProviderInfo(
            id="openai-compatible",
            label=label,
            kind="openai-compatible",
            remote=remote,
            can_pull=False,
            can_delete=False,
            base_url=self.base_url,
        )

    async def generate(self, model: str, prompt: str) -> str:
        """Return the completion text for ``prompt`` on ``model``.

        The prompt is sent as the content of one user message. Response
        content may be a string or a list of text parts.

        Args:
            model: Name of the model to run.
            prompt: Text sent to the model.

        Returns:
            The completion text.

        Raises:
            RuntimeError: The request failed, ``choices`` was empty, the
                message had no content, or the text was blank. The message
                does not include the API key or the response body.
        """
        logger.info("Running OpenAI-compatible model %s (%s characters)", model, len(prompt))
        payload = await self._request(
            "POST",
            _CHAT_PATH,
            json_body={
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "stream": False,
            },
        )
        return _completion_text(payload)

    async def list_models(self) -> list[dict[str, Any]]:
        """Return the models advertised by ``GET /v1/models``.

        Each entry has ``name`` and ``remote``. ``remote`` follows
        ``info.remote``. ``size`` and ``modified_at`` are omitted.

        Returns:
            One entry per ``data`` item that has a string ``id``.

        Raises:
            RuntimeError: The model list could not be fetched. The message
                does not include the API key or the response body.
        """
        payload = await self._request("GET", _MODELS_PATH)
        data = payload.get("data")
        if not isinstance(data, list):
            return []
        remote = self.info.remote
        models: list[dict[str, Any]] = []
        for item in data:
            if not isinstance(item, dict):
                continue
            name = item.get("id")
            if not isinstance(name, str):
                continue
            models.append({"name": name, "remote": remote})
        return models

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
        """Close the HTTP client when this gateway opened it."""
        if self._owns_client:
            await self._client.aclose()

    async def _request(
        self,
        method: str,
        path: str,
        json_body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Send one JSON request and return the object body.

        Args:
            method: HTTP method.
            path: Absolute path on the server, including the leading slash.
            json_body: JSON object to send. Omitted for a request with no
                body.

        Returns:
            The decoded JSON object.

        Raises:
            RuntimeError: The request failed, timed out, or the body was not
                a JSON object. The client error is not chained. The message
                does not include the API key or the response body.
        """
        kwargs: dict[str, Any] = {"headers": self._auth_headers()}
        if json_body is not None:
            kwargs["json"] = json_body
        outcome = ""
        try:
            response = await self._client.request(method, f"{self.base_url}{path}", **kwargs)
        except httpx.TimeoutException:
            outcome = "timeout"
        except httpx.HTTPError:
            outcome = "error"
        if outcome == "timeout":
            logger.warning("OpenAI-compatible request timed out")
            raise RuntimeError("OpenAI-compatible request timed out")
        if outcome == "error":
            logger.warning("OpenAI-compatible request failed")
            raise RuntimeError("OpenAI-compatible request failed")
        if response.status_code == 401:
            logger.warning("OpenAI-compatible request was unauthorized")
            raise RuntimeError("OpenAI-compatible request was unauthorized")
        if response.is_error:
            logger.warning(
                "OpenAI-compatible request failed with status %s",
                response.status_code,
            )
            raise RuntimeError(f"OpenAI-compatible request failed with status {response.status_code}")
        return _json_object(response)

    def _auth_headers(self) -> dict[str, str]:
        """Return a bearer header when a non-blank API key is configured.

        Returns:
            ``Authorization`` set to ``Bearer`` plus the stripped key, or an
            empty mapping when there is no key.
        """
        if self._api_key is None:
            return {}
        token = self._api_key.get_secret_value().strip()
        if not token:
            return {}
        return {"Authorization": f"Bearer {token}"}


def _json_object(response: httpx.Response) -> dict[str, Any]:
    """Decode a response body that must be a JSON object.

    Args:
        response: Successful HTTP response.

    Returns:
        The decoded object.

    Raises:
        RuntimeError: The body is not JSON, or the JSON value is not an
            object. The message does not include the body.
    """
    try:
        payload = response.json()
    except ValueError:
        payload = None
        invalid_json = True
    else:
        invalid_json = False
    if invalid_json:
        logger.warning("OpenAI-compatible response was not JSON")
        raise RuntimeError("OpenAI-compatible response was not JSON")
    if not isinstance(payload, dict):
        raise RuntimeError("OpenAI-compatible response was not a JSON object")
    return payload


def _completion_text(payload: dict[str, Any]) -> str:
    """Return the assistant text from a chat completion payload.

    Args:
        payload: JSON object from ``/v1/chat/completions``.

    Returns:
        The completion text, with the original spacing kept.

    Raises:
        RuntimeError: ``choices`` is empty, the message has no content, or
            the text is blank. The message does not include the payload.
    """
    choices = payload.get("choices")
    if not isinstance(choices, list) or not choices:
        raise RuntimeError("No choices in the OpenAI-compatible response")
    message = choices[0].get("message") if isinstance(choices[0], dict) else None
    if not isinstance(message, dict) or message.get("content") is None:
        raise RuntimeError("No content in the OpenAI-compatible response")
    text = _text_from_content(message.get("content"))
    if text.strip() == "":
        raise RuntimeError("No response received from the OpenAI-compatible model")
    return text


def _text_from_content(content: Any) -> str:
    """Join text from a chat message ``content`` field.

    A string is returned unchanged. A list contributes string parts and the
    ``text`` of parts whose ``type`` is ``text``, with no separator. Other
    parts are skipped.

    Args:
        content: Message content from a chat completion.

    Returns:
        The joined text, which may be empty or blank.
    """
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""
    parts: list[str] = []
    for part in content:
        if isinstance(part, str):
            parts.append(part)
        elif isinstance(part, dict) and part.get("type") == "text" and isinstance(part.get("text"), str):
            parts.append(part["text"])
    return "".join(parts)
