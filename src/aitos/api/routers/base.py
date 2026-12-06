"""Base class for resource routers."""

from abc import ABC, abstractmethod

from fastapi import APIRouter, FastAPI


class BaseRouter(ABC):
    """Owns one ``APIRouter`` and knows how to attach it to the app."""

    prefix: str = ""
    tags: list[str] = []

    def __init__(self) -> None:
        self.router = APIRouter(prefix=self.prefix, tags=list(self.tags))
        self.configure()

    @abstractmethod
    def configure(self) -> None:
        """Register this resource's routes."""

    def register(self, app: FastAPI) -> None:
        app.include_router(self.router)

    def add(self, path: str, endpoint, *, methods: list[str], **kwargs) -> None:
        """Register ``path`` without a trailing slash so the OpenAPI path matches the spec."""

        self.router.add_api_route(path, endpoint, methods=methods, **kwargs)
