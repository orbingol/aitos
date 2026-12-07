"""Ollama model routes.

``/api/ollama`` lists models installed on the configured Ollama service, returns
the recommended set from the prompt catalog, and installs or deletes a model.
"""

from datetime import UTC, datetime

from fastapi import Depends

from aitos.api.deps import get_container
from aitos.api.errors import AppError, BadRequestError
from aitos.api.responses import error_responses
from aitos.api.routers.base import BaseRouter
from aitos.api.schemas.generated import (
    ModelDeleteResponse,
    ModelNameRequest,
    ModelPullResponse,
    OllamaModel,
    OllamaTagsResponse,
    RecommendedModel,
    RecommendedModelsResponse,
)
from aitos.container import ServiceContainer
from aitos.services.errors import ProviderOperationError


class OllamaRouter(BaseRouter):
    """List, install, and delete models on the configured Ollama service.

    The recommended-model route reads the prompt catalog. Listing calls the
    Ollama gateway. Pull and delete go through the provider registry for
    ``ollama``. A gateway failure becomes status 500. A provider that cannot
    pull or delete is status 409.
    """

    prefix = "/api/ollama"
    tags = ["ollama"]

    def configure(self) -> None:
        """Register the model routes."""
        self.add(
            "/tags",
            self.list_models,
            methods=["GET"],
            response_model=OllamaTagsResponse,
            responses=error_responses(500),
            summary="List installed Ollama models",
            operation_id="listModels",
        )
        self.add(
            "/recommended-models",
            self.recommended_models,
            methods=["GET"],
            response_model=RecommendedModelsResponse,
            responses=error_responses(500),
            summary="List recommended models",
            operation_id="listRecommendedModels",
        )
        self.add(
            "/pull",
            self.pull_model,
            methods=["POST"],
            response_model=ModelPullResponse,
            responses=error_responses(400, 500),
            summary="Install an Ollama model",
            operation_id="pullModel",
        )
        self.add(
            "/delete",
            self.delete_model,
            methods=["DELETE"],
            response_model=ModelDeleteResponse,
            responses=error_responses(400, 500),
            summary="Delete an Ollama model",
            operation_id="deleteModel",
        )

    async def list_models(
        self,
        container: ServiceContainer = Depends(get_container),
    ) -> OllamaTagsResponse:
        """List the models installed on Ollama.

        Args:
            container: Services that call Ollama.

        Returns:
            Installed models. A missing modification time is filled with the current time.

        Raises:
            AppError: The model list could not be fetched. The response status is 500.
        """
        try:
            listed = await container.ollama.list_models()
        except Exception as exc:
            raise AppError("Failed to fetch models from Ollama", status_code=500) from exc
        models = [OllamaModel.model_validate(self._with_timestamp(item)) for item in listed]
        return OllamaTagsResponse(models=models)

    async def recommended_models(
        self,
        container: ServiceContainer = Depends(get_container),
    ) -> RecommendedModelsResponse:
        """List the models the prompt catalog recommends.

        Args:
            container: Services that read the catalog.

        Returns:
            Recommended model names.

        Raises:
            AppError: The catalog could not be loaded. The response status is 500.
        """
        try:
            names = container.catalog.recommended()
        except Exception as exc:
            raise AppError("Failed to load recommended models", status_code=500) from exc
        return RecommendedModelsResponse(models=[RecommendedModel.model_validate(item) for item in names])

    async def pull_model(
        self,
        body: ModelNameRequest,
        container: ServiceContainer = Depends(get_container),
    ) -> ModelPullResponse:
        """Install a model on Ollama.

        Args:
            body: Model name to install.
            container: Services that call Ollama.

        Returns:
            Confirmation that the install finished, plus the status text from Ollama.

        Raises:
            BadRequestError: The model name is missing.
            ProviderOperationError: Ollama cannot pull models. The response
                status is 409.
            AppError: The model could not be installed. The response status is 500.
        """
        if not body.name:
            raise BadRequestError("Model name is required")
        try:
            status = await container.providers.pull("ollama", body.name)
        except ProviderOperationError:
            raise
        except Exception as exc:
            raise AppError(f"Failed to install model: {exc}", status_code=500) from exc
        return ModelPullResponse(
            success=True,
            message=f"Model {body.name} installation completed",
            status=status,
        )

    async def delete_model(
        self,
        body: ModelNameRequest,
        container: ServiceContainer = Depends(get_container),
    ) -> ModelDeleteResponse:
        """Delete a model from Ollama.

        Args:
            body: Model name to delete.
            container: Services that call Ollama.

        Returns:
            Confirmation that the model was deleted.

        Raises:
            BadRequestError: The model name is missing.
            ProviderOperationError: Ollama cannot delete models. The response
                status is 409.
            AppError: The model could not be deleted. The response status is 500.
        """
        if not body.name:
            raise BadRequestError("Model name is required")
        try:
            await container.providers.delete("ollama", body.name)
        except ProviderOperationError:
            raise
        except Exception as exc:
            raise AppError(f"Failed to delete model: {exc}", status_code=500) from exc
        return ModelDeleteResponse(success=True, message=f"Model {body.name} deleted successfully")

    @staticmethod
    def _with_timestamp(item: dict) -> dict:
        if item.get("modified_at"):
            return item
        return {**item, "modified_at": datetime.now(UTC)}
