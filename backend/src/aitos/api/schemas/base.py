"""Base model for schemas generated from the OpenAPI document."""

from pydantic import BaseModel, ConfigDict


class APIModel(BaseModel):
    """Accept either the spec's camelCase names or the Python field names."""

    model_config = ConfigDict(populate_by_name=True)
