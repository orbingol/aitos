"""Configured model providers for this process.

The API and the CLI share one registry. Ollama is always available. An
OpenAI-compatible server is added when its URL is set. This module does not
import the API or the database.
"""

from typing import Any, cast

from aitos.config import Settings
from aitos.gateways.llm import LLMProvider, ModelManager, ProviderInfo
from aitos.gateways.ollama import OllamaClient
from aitos.gateways.openai_compat import OpenAICompatGateway
from aitos.services.errors import ProviderOperationError, UnknownProviderError
from aitos.utilities.secrets import read_secret_file


class ProviderRegistry:
    """The model providers this process can call.

    Args:
        providers: Configured providers, with Ollama first. The entry whose id
            is ``ollama`` is the default.

    Attributes:
        default: The ollama provider.
    """

    def __init__(self, providers: list[LLMProvider]) -> None:
        self._providers = tuple(providers)
        self._by_id = {provider.info.id: provider for provider in self._providers}
        self.default = self._by_id["ollama"]

    def get(self, provider_id: str) -> LLMProvider:
        """Return the provider with this id.

        Args:
            provider_id: Id from the provider list.

        Returns:
            The configured provider.

        Raises:
            UnknownProviderError: No configured provider has this id.
        """
        provider = self._by_id.get(provider_id)
        if provider is None:
            raise UnknownProviderError(f"Unknown provider: {provider_id}")
        return provider

    def all(self) -> list[LLMProvider]:
        """Return the configured providers.

        Ollama is always included. The OpenAI-compatible provider is included
        only when its URL is set.

        Returns:
            The providers in registration order.
        """
        return list(self._providers)

    async def pull(self, provider_id: str, name: str) -> str:
        """Download a model when the provider allows it.

        Args:
            provider_id: Configured provider to call.
            name: Model name to install.

        Returns:
            The status text from the provider.

        Raises:
            UnknownProviderError: No configured provider has this id.
            ProviderOperationError: The provider cannot pull models.
        """
        provider = self.get(provider_id)
        if not provider.info.can_pull:
            raise ProviderOperationError(f"Provider {provider_id} cannot pull models")
        return await cast(ModelManager, provider).pull(name)

    async def delete(self, provider_id: str, name: str) -> None:
        """Delete a model when the provider allows it.

        Args:
            provider_id: Configured provider to call.
            name: Model name to delete.

        Raises:
            UnknownProviderError: No configured provider has this id.
            ProviderOperationError: The provider cannot delete models.
        """
        provider = self.get(provider_id)
        if not provider.info.can_delete:
            raise ProviderOperationError(f"Provider {provider_id} cannot delete models")
        await cast(ModelManager, provider).delete(name)


class _OllamaProvider:
    """Ollama provider that delegates to the process client.

    The registry does not open a second Ollama client. Calls go to the client
    the application already holds.

    Args:
        client: Ollama client already opened for this process.
        base_url: Ollama server URL shown in the provider list.

    Attributes:
        info: Identity and capabilities reported for Ollama.
    """

    def __init__(self, client: OllamaClient, *, base_url: str) -> None:
        self._client = client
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
        """Return the completion from the injected client.

        Args:
            model: Model name to run.
            prompt: Text sent to the model.

        Returns:
            The completion text.
        """
        return await self._client.generate(model, prompt)

    async def list_models(self) -> list[dict[str, Any]]:
        """Return the models reported by the injected client.

        Returns:
            The client's model records, including ``remote`` when it sets one.
        """
        return await self._client.list_models()

    async def pull(self, name: str) -> str:
        """Download ``name`` through the injected client.

        Args:
            name: Model name to install.

        Returns:
            The status text from the client.
        """
        return await self._client.pull(name)

    async def delete(self, name: str) -> None:
        """Delete ``name`` through the injected client.

        Args:
            name: Model name to delete.
        """
        await self._client.delete(name)

    async def healthy(self) -> bool:
        """Report whether the injected client can answer.

        Returns:
            True when the client is usable.
        """
        return await self._client.healthy()

    async def aclose(self) -> None:
        """Close the injected client."""
        await self._client.aclose()


def build_registry(settings: Settings, ollama: OllamaClient) -> ProviderRegistry:
    """Build the process registry from settings and the open Ollama client.

    The Ollama entry delegates to ``ollama``. A second Ollama client is not
    opened. When ``openai_compat_url`` is non-empty, the OpenAI-compatible
    gateway is constructed once. Its API key is read from
    ``openai_compat_api_key_file`` at this moment and is not read again.

    Args:
        settings: Process configuration.
        ollama: Ollama client already opened for this process. Tests pass the
            same fake the application was given.

    Returns:
        The registry. Ollama is ``default``.
    """
    providers: list[LLMProvider] = [_OllamaProvider(ollama, base_url=settings.ollama_url)]
    if settings.openai_compat_url:
        providers.append(
            OpenAICompatGateway(
                settings.openai_compat_url,
                label=settings.openai_compat_label,
                remote=settings.openai_compat_remote,
                api_key=read_secret_file(settings.openai_compat_api_key_file),
                timeout=settings.llm_timeout_s,
            )
        )
    return ProviderRegistry(providers)
