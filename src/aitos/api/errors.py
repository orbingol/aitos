"""API errors and the handlers that render them as ``{"error": "..."}``."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from aitos.services.errors import (
    EmptyTextError,
    ExtractionFailedError,
    InputFileError,
    UnsupportedFileError,
)

logger = logging.getLogger(__name__)

_CLIENT_EXTRACTION_ERRORS = (UnsupportedFileError, EmptyTextError, InputFileError)


class AppError(Exception):
    """An error with an HTTP status and a client-facing message."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class BadRequestError(AppError):
    """The caller omitted or malformed a required value."""

    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=400)


class NotFoundError(AppError):
    """The requested record does not exist."""

    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=404)


class ErrorHandlers:
    """Register exception handlers that keep the frontend error shape."""

    def register(self, app: FastAPI) -> None:
        app.add_exception_handler(AppError, self.app_error)
        for error_type in _CLIENT_EXTRACTION_ERRORS:
            app.add_exception_handler(error_type, self.extraction_rejected)
        app.add_exception_handler(ExtractionFailedError, self.extraction_failed)
        app.add_exception_handler(RequestValidationError, self.validation_error)
        app.add_exception_handler(StarletteHTTPException, self.http_error)
        app.add_exception_handler(Exception, self.unhandled_error)

    async def app_error(self, request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse({"error": exc.message}, status_code=exc.status_code)

    async def extraction_rejected(self, request: Request, exc: Exception) -> JSONResponse:
        return JSONResponse({"error": str(exc)}, status_code=400)

    async def extraction_failed(self, request: Request, exc: ExtractionFailedError) -> JSONResponse:
        logger.error(
            "Extraction failed on %s %s",
            request.method,
            request.url.path,
            exc_info=exc,
        )
        return JSONResponse({"error": str(exc)}, status_code=502)

    async def validation_error(self, request: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse({"error": _validation_message(exc)}, status_code=400)

    async def http_error(self, request: Request, exc: StarletteHTTPException) -> JSONResponse:
        detail = exc.detail if isinstance(exc.detail, str) else "Request failed"
        return JSONResponse({"error": detail}, status_code=exc.status_code)

    async def unhandled_error(self, request: Request, exc: Exception) -> JSONResponse:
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
