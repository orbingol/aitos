"""API errors and the handlers that render them as ``{"error": "..."}``.

Routers and services raise these errors while handling a request. The handlers
registered on the app turn these errors and validation failures into the JSON
body the frontend reads.
"""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from aitos.services.errors import (
    EmptyTextError,
    ExtractionFailedError,
    InputFileError,
    ProviderOperationError,
    UnsupportedFileError,
)

logger = logging.getLogger(__name__)

_CLIENT_EXTRACTION_ERRORS = (UnsupportedFileError, EmptyTextError, InputFileError)


class AppError(Exception):
    """An error with an HTTP status and a client-facing message.

    Handlers render ``message`` as ``{"error": "..."}`` and send ``status_code``.

    Args:
        message: Text the client reads from the error body.
        status_code: HTTP status sent with that body. Defaults to 400.
    """

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class BadRequestError(AppError):
    """The caller omitted or malformed a required value.

    The response status is 400.

    Args:
        message: Text the client reads from the error body.
    """

    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=400)


class NotFoundError(AppError):
    """The requested record does not exist.

    The response status is 404.

    Args:
        message: Text the client reads from the error body.
    """

    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=404)


class ErrorHandlers:
    """Register exception handlers that keep the frontend error shape.

    ``register`` attaches one handler per error family. Every handler responds
    with ``{"error": "..."}`` and the status for that family.
    """

    def register(self, app: FastAPI) -> None:
        """Attach the error handlers to the application.

        Args:
            app: Application that should render errors as ``{"error": "..."}``.
        """
        app.add_exception_handler(AppError, self.app_error)
        app.add_exception_handler(ProviderOperationError, self.provider_operation)
        for error_type in _CLIENT_EXTRACTION_ERRORS:
            app.add_exception_handler(error_type, self.extraction_rejected)
        app.add_exception_handler(ExtractionFailedError, self.extraction_failed)
        app.add_exception_handler(RequestValidationError, self.validation_error)
        app.add_exception_handler(StarletteHTTPException, self.http_error)
        app.add_exception_handler(Exception, self.unhandled_error)

    async def app_error(self, request: Request, exc: AppError) -> JSONResponse:
        """Render an application error with its status and message.

        Args:
            request: Request being handled.
            exc: Error raised while handling the request.

        Returns:
            The error body, using the exception message and status.
        """
        return JSONResponse({"error": exc.message}, status_code=exc.status_code)

    async def provider_operation(self, request: Request, exc: ProviderOperationError) -> JSONResponse:
        """Render a refused provider operation as status 409.

        Args:
            request: Request being handled.
            exc: Pull or delete that this provider cannot perform.

        Returns:
            The error body, with the exception text.
        """
        return JSONResponse({"error": str(exc)}, status_code=409)

    async def extraction_rejected(self, request: Request, exc: Exception) -> JSONResponse:
        """Render a rejected upload as status 400.

        The handler is registered for unsupported files, empty extraction, and
        unreadable input.

        Args:
            request: Request being handled.
            exc: Rejection raised while extracting text.

        Returns:
            The error body, with the exception text.
        """
        return JSONResponse({"error": str(exc)}, status_code=400)

    async def extraction_failed(self, request: Request, exc: ExtractionFailedError) -> JSONResponse:
        """Log a failed extraction and render it as status 502.

        Args:
            request: Request being handled. The log line includes its method and path.
            exc: Failure raised while reading the file.

        Returns:
            The error body, with the exception text.
        """
        logger.error(
            "Extraction failed on %s %s",
            request.method,
            request.url.path,
            exc_info=exc,
        )
        return JSONResponse({"error": str(exc)}, status_code=502)

    async def validation_error(self, request: Request, exc: RequestValidationError) -> JSONResponse:
        """Render a request-validation failure as status 400.

        Args:
            request: Request being handled.
            exc: Validation errors for the body, path, or query.

        Returns:
            The error body. The message names the first invalid field when it has one.
        """
        return JSONResponse({"error": _validation_message(exc)}, status_code=400)

    async def http_error(self, request: Request, exc: StarletteHTTPException) -> JSONResponse:
        """Render an HTTP exception in the shared error envelope.

        Args:
            request: Request being handled.
            exc: HTTP failure raised before the route returned a body.

        Returns:
            The error body. A non-text detail becomes ``Request failed``.
        """
        detail = exc.detail if isinstance(exc.detail, str) else "Request failed"
        return JSONResponse({"error": detail}, status_code=exc.status_code)

    async def unhandled_error(self, request: Request, exc: Exception) -> JSONResponse:
        """Log an unexpected error and render it as status 500.

        Args:
            request: Request being handled. The log line includes its method and path.
            exc: Exception that no earlier handler claimed.

        Returns:
            The error body, with the exception text.
        """
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse({"error": str(exc)}, status_code=500)


def _validation_message(exc: RequestValidationError) -> str:
    errors = exc.errors()
    if not errors:
        return "Request validation failed"
    first = errors[0]
    location = [str(part) for part in first.get("loc", []) if part not in {"body", "query"}]
    message = str(first.get("msg", "Invalid request"))
    if location:
        return f"{'.'.join(location)}: {message}"
    return message
