"""YAML file loading.

Prompt templates, ``recommended-models.yaml``, and the OpenAPI document are
read here as mappings before a service or the docs route uses the data.
"""

from pathlib import Path
from typing import Any

import yaml


def load_yaml(path: Path) -> dict[str, Any]:
    """Load a YAML file that must contain a mapping.

    Args:
        path: YAML file to read. It is decoded as UTF-8.

    Returns:
        The top-level mapping.

    Raises:
        FileNotFoundError: ``path`` does not exist.
        UnicodeDecodeError: The file is not valid UTF-8.
        ValueError: The top level is not a mapping. An empty file takes this
            path, because it loads as no value.
        yaml.YAMLError: The file is not valid YAML.
    """
    with path.open(encoding="utf-8") as handle:
        loaded = yaml.safe_load(handle)
    if not isinstance(loaded, dict):
        raise ValueError(f"YAML file must contain a mapping: {path}")
    return loaded
