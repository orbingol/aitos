"""Apache Tika HTTP client.

Extraction puts the bytes of an uploaded file on ``/tika`` and reads the
plain-text body. Health checks request ``/version``. The application creates
the client from ``tika_url`` and ``tika_timeout_ms``, and closes it when the
process shuts down.
"""

import httpx


class TikaClient:
    """Extract plain text by putting a file on Tika's ``/tika`` endpoint.

    Args:
        base_url: Tika server. A trailing slash is removed.
        timeout_ms: How long one request may run, in milliseconds.
        client: HTTP client to use. When omitted, one is opened for this
            instance and closed by ``aclose``.
    """

    def __init__(
        self,
        base_url: str,
        timeout_ms: int,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._owns_client = client is None
        timeout = httpx.Timeout(timeout_ms / 1000)
        self._client = client or httpx.AsyncClient(timeout=timeout)

    async def extract_text(self, data: bytes) -> str:
        """Return the plain text Tika extracted from ``data``.

        Args:
            data: Contents of the uploaded file.

        Returns:
            The response body.

        Raises:
            TimeoutError: The request took longer than ``timeout_ms``.
            RuntimeError: Tika responded with an error status. The message
                includes the reason phrase.
        """
        try:
            response = await self._client.put(
                f"{self._base_url}/tika",
                content=data,
                headers={
                    "Accept": "text/plain",
                    "Content-Type": "application/octet-stream",
                },
            )
        except httpx.TimeoutException as exc:
            raise TimeoutError("Tika request timed out") from exc
        if response.is_error:
            raise RuntimeError(f"Tika server error: {response.reason_phrase}")
        return response.text

    async def healthy(self) -> bool:
        """Report whether ``GET /version`` succeeded.

        Returns:
            True when the status is successful. False when the request fails
            or the status is an error.
        """
        try:
            response = await self._client.get(f"{self._base_url}/version")
        except httpx.HTTPError:
            return False
        return response.is_success

    async def aclose(self) -> None:
        """Close the HTTP client when this object opened it."""
        if self._owns_client:
            await self._client.aclose()
