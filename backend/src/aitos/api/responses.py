"""Shared OpenAPI response declarations."""

from typing import Any

from aitos.api.schemas.generated import ErrorResponse

_DESCRIPTIONS = {
    400: "The request is missing a required value or is otherwise invalid.",
    404: "No record exists for the given id.",
    500: "The server or a downstream dependency failed.",
}


def error_responses(*codes: int) -> dict[int, dict[str, Any]]:
    return {code: {"model": ErrorResponse, "description": _DESCRIPTIONS[code]} for code in codes}
