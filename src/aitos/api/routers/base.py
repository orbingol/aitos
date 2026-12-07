"""Base class for resource routers.

A subclass sets a prefix and tags, registers its routes, and is mounted on the
app at startup. Paths are registered without a trailing slash so they match the
OpenAPI document.
"""

from abc import ABC, abstractmethod

from fastapi import APIRouter, FastAPI


class BaseRouter(ABC):
    """Owns one ``APIRouter`` and knows how to attach it to the app.

    Subclasses set ``prefix`` and ``tags``, then register routes from
    ``configure``. The application calls ``register`` at startup.

    Attributes:
        prefix: Path prefix for every route on this router.
        tags: OpenAPI tags applied to those routes.
    """

    prefix: str = ""
    tags: list[str] = []

    def __init__(self) -> None:
        self.router = APIRouter(prefix=self.prefix, tags=list(self.tags))
        self.configure()

    @abstractmethod
    def configure(self) -> None:
        """Register this resource's routes."""

    def register(self, app: FastAPI) -> None:
        """Mount this router on the application.

        Args:
            app: Application that should serve these routes.
        """
        app.include_router(self.router)

    def add(self, path: str, endpoint, *, methods: list[str], **kwargs) -> None:
        """Register ``path`` without a trailing slash so the OpenAPI path matches the spec.

        Args:
            path: Route path, relative to the router prefix, with no trailing slash.
            endpoint: Handler invoked for the route.
            methods: HTTP methods this path accepts.
            **kwargs: Further arguments forwarded to ``APIRouter.add_api_route``.
        """
        self.router.add_api_route(path, endpoint, methods=methods, **kwargs)
