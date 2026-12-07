"""Shared OpenAPI response declarations.

Routers pass these maps to route registration so each operation documents the
``{"error": "..."}`` body for the status codes it can return.
"""

from typing import Any

from aitos.api.schemas.generated import ErrorResponse

_DESCRIPTIONS = {
    400: "The request is missing a required value or is otherwise invalid.",
    404: "No record exists for the given id.",
    409: "This provider cannot pull or delete models.",
    500: "The server or a downstream dependency failed.",
}


def error_responses(*codes: int) -> dict[int, dict[str, Any]]:
    """Build OpenAPI error responses for the given status codes.

    Args:
        codes: Status codes the route can return. Each code needs a known description.

    Returns:
        A map from status code to the shared error model and its description.

    Raises:
        KeyError: ``codes`` includes a status that has no description here.
    """
    return {code: {"model": ErrorResponse, "description": _DESCRIPTIONS[code]} for code in codes}
