"""Provider routes.

``GET /api/providers`` lists the providers this process can call.
``GET /api/providers/{id}/models`` lists the models one provider exposes.
Responses name the provider and its models. They never include a key or a URL.
"""

from typing import Any

from fastapi import Depends

from aitos.api.deps import get_container
from aitos.api.errors import AppError, NotFoundError
from aitos.api.responses import error_responses
from aitos.api.routers.base import BaseRouter
from aitos.api.schemas.generated import (
    Provider,
    ProviderModel,
    ProviderModelsResponse,
    ProvidersResponse,
)
from aitos.container import ServiceContainer
from aitos.gateways.llm import LLMProvider
from aitos.services.errors import UnknownProviderError


class ProvidersRouter(BaseRouter):
    """List configured providers and the models each one exposes.

    The list is safe to show in the browser. It has no endpoint URL and no
    API key. An unknown provider id is status 404.
    """

    prefix = "/api/providers"
    tags = ["providers"]

    def configure(self) -> None:
        """Register the provider routes."""
        self.add(
            "",
            self.list_providers,
            methods=["GET"],
            response_model=ProvidersResponse,
            responses=error_responses(500),
            summary="List configured providers",
            operation_id="listProviders",
        )
        self.add(
            "/{id}/models",
            self.list_models,
            methods=["GET"],
            response_model=ProviderModelsResponse,
            responses=error_responses(404, 500),
            summary="List models for one provider",
            operation_id="listProviderModels",
        )

    async def list_providers(
        self,
        container: ServiceContainer = Depends(get_container),
    ) -> ProvidersResponse:
        """Return the providers this process can call.

        Args:
            container: Services that hold the provider registry.

        Returns:
            The configured providers and whether each one answered. A probe
            that fails is reported as not healthy.
        """
        providers = []
        for provider in container.providers.all():
            info = provider.info
            providers.append(
                Provider(
                    id=info.id,
                    label=info.label,
                    kind=info.kind,
                    remote=info.remote,
                    can_pull=info.can_pull,
                    can_delete=info.can_delete,
                    healthy=await _healthy(provider),
                )
            )
        return ProvidersResponse(providers=providers)

    async def list_models(
        self,
        id: str,
        container: ServiceContainer = Depends(get_container),
    ) -> ProviderModelsResponse:
        """Return the models one provider exposes.

        Args:
            id: Provider id from the provider list.
            container: Services that hold the provider registry.

        Returns:
            Models for that provider. ``remote`` is the flag the provider
            reported on each model.

        Raises:
            NotFoundError: No configured provider has this id.
            AppError: The model list could not be fetched. The response status
                is 500. The message does not include the provider URL or key.
        """
        try:
            provider = container.providers.get(id)
        except UnknownProviderError as exc:
            raise NotFoundError("Provider not found") from exc
        try:
            listed = await provider.list_models()
        except Exception as exc:
            raise AppError(f"Failed to fetch models from {id}", status_code=500) from exc
        return ProviderModelsResponse(models=[_provider_model(item) for item in listed])


async def _healthy(provider: LLMProvider) -> bool:
    """Return whether the provider answered a health probe.

    A probe that raises is reported as false. The error text is dropped so a
    URL or a key cannot reach the response.

    Args:
        provider: Provider to ask.

    Returns:
        True when ``healthy`` returns true.
    """
    try:
        return bool(await provider.healthy())
    except Exception:
        return False


def _provider_model(item: dict[str, Any]) -> ProviderModel:
    """Map one gateway model record onto the provider model schema.

    Args:
        item: Model record from the gateway. ``name`` is the model id.
            ``remote`` is the provider's flag for that model.

    Returns:
        The schema object. A missing ``remote`` flag is true when the tag is
        ``cloud`` or ends with ``-cloud``.
    """
    name = str(item.get("name") or "")
    size = item.get("size")
    remote = item.get("remote")
    if not isinstance(remote, bool):
        tag = name.rsplit(":", 1)[-1]
        remote = tag == "cloud" or tag.endswith("-cloud")
    return ProviderModel(
        name=name,
        remote=remote,
        size=size if isinstance(size, int) else None,
        modified_at=item.get("modified_at") or None,
    )
