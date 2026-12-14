"""Shared contracts for language-model providers.

Analysis calls ``generate``. Model routes call ``list_models``, and a
provider that can install models also implements ``ModelManager``.
``OllamaGateway`` implements both. ``OpenAICompatGateway`` implements the
provider contract. Neither type imports FastAPI or the database.
"""

from dataclasses import dataclass
from typing import Any, Literal, Protocol

ProviderKind = Literal["ollama", "openai-compatible"]


@dataclass(frozen=True)
class ProviderInfo:
    """Identity and capabilities of one language-model provider.

    Args:
        id: Stable identifier, such as ``ollama`` or ``openai-compatible``.
        label: Text shown for this provider.
        kind: Which client implementation serves the provider.
        remote: True when the provider runs outside this machine.
        can_pull: True when the provider can download a model.
        can_delete: True when the provider can delete a model.
        base_url: Server origin this provider calls. Never includes an API key.
            ``None`` when the URL is unknown.
    """

    id: str
    label: str
    kind: ProviderKind
    remote: bool
    can_pull: bool
    can_delete: bool
    base_url: str | None = None


class LLMProvider(Protocol):
    """Completions and model listing for one provider.

    ``info`` names the provider and what it can do. ``generate`` returns
    completion text. ``list_models`` returns the models it exposes. Each
    model dict includes ``remote``. ``healthy`` reports whether listing
    succeeded. ``aclose`` releases the HTTP client.
    """

    info: ProviderInfo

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
        """Return the models this provider exposes.

        Each entry includes ``name`` and ``remote``.

        Returns:
            The models. The list is empty when the provider has none.
        """
        ...

    async def healthy(self) -> bool:
        """Report whether the provider can answer a request.

        Returns:
            True when the provider is usable.
        """
        ...

    async def aclose(self) -> None:
        """Close the underlying HTTP client."""
        ...


class ModelManager(Protocol):
    """Install and remove models.

    A provider with ``can_pull`` and ``can_delete`` set implements this
    protocol. Pull returns the last status line. Delete removes the model.
    """

    async def pull(self, name: str) -> str:
        """Download ``name`` and return the last status line.

        Args:
            name: Model name to install.

        Returns:
            The last status reported while downloading.
        """
        ...

    async def delete(self, name: str) -> None:
        """Delete ``name`` from the provider.

        Args:
            name: Model name to delete.
        """
        ...
