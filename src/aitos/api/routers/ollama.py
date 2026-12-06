"""Ollama model routes."""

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


class OllamaRouter(BaseRouter):
    """List, install, and delete models on the configured Ollama service."""

    prefix = "/api/ollama"
    tags = ["ollama"]

    def configure(self) -> None:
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
        if not body.name:
            raise BadRequestError("Model name is required")
        try:
            status = await container.ollama.pull(body.name)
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
        if not body.name:
            raise BadRequestError("Model name is required")
        try:
            await container.ollama.delete(body.name)
        except Exception as exc:
            raise AppError(f"Failed to delete model: {exc}", status_code=500) from exc
        return ModelDeleteResponse(success=True, message=f"Model {body.name} deleted successfully")

    @staticmethod
    def _with_timestamp(item: dict) -> dict:
        if item.get("modified_at"):
            return item
        return {**item, "modified_at": datetime.now(UTC)}
