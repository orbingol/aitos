"""Apache Tika HTTP client."""

import httpx


class TikaClient:
    """Extract plain text by putting a file on Tika's ``/tika`` endpoint."""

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
        try:
            response = await self._client.get(f"{self._base_url}/version")
        except httpx.HTTPError:
            return False
        return response.is_success

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()
