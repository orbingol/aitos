"""Base model for schemas generated from the OpenAPI document.

Code generation subclasses this base. Handlers can pass Python field names
while request and response JSON keeps the camelCase names from the spec.
"""

from pydantic import BaseModel, ConfigDict


class APIModel(BaseModel):
    """Accept either the spec's camelCase names or the Python field names.

    Attributes:
        model_config: Allows both the alias and the field name to populate a model.
    """

    model_config = ConfigDict(populate_by_name=True)
