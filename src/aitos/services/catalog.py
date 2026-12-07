"""Recommended Ollama model tags from the prompt catalog.

The models route and ``aitos setup`` read this list when they suggest which
tags to pull. Entries come from ``recommended-models.yaml`` beside the prompt
templates. When MLX is enabled, the first Apple alternative replaces the
standard name.
"""

from pathlib import Path
from typing import Any

from aitos.utilities.yaml_io import load_yaml

_APPLE = "apple"


class ModelCatalog:
    """Read ``recommended-models.yaml``.

    When ``mlx`` is true, the first ``apple`` tag in an entry's ``alt`` list
    replaces ``name``. Other alternatives stay unused until a selector exists
    for them. Entries without an Apple tag keep their standard name.

    Args:
        prompts_dir: Directory that contains ``recommended-models.yaml``.
        mlx: When true, prefer the first ``apple`` alternative as ``name``.
            Defaults to false.
    """

    def __init__(self, prompts_dir: Path, mlx: bool = False) -> None:
        self._path = prompts_dir / "recommended-models.yaml"
        self._mlx = mlx

    def recommended(self) -> list[dict[str, str]]:
        """Return the recommended model entries.

        A non-empty string is kept as its stripped text. A mapping is kept when
        ``name`` is non-empty text; with MLX on, the first ``apple``
        alternative replaces that name. Anything else is dropped. A missing
        file, or a file whose ``models`` value is not a list, yields an empty
        result.

        Returns:
            One mapping per kept entry, each with a ``name`` key.

        Raises:
            ValueError: The file exists and its top level is not a mapping.
            yaml.YAMLError: The file is not valid YAML.
        """
        if not self._path.is_file():
            return []
        parsed = load_yaml(self._path)
        models = parsed.get("models")
        if not isinstance(models, list):
            return []
        return [item for item in (_normalize(entry, self._mlx) for entry in models) if item is not None]


def _normalize(entry: Any, mlx: bool) -> dict[str, str] | None:
    if isinstance(entry, str) and entry.strip():
        return {"name": entry.strip()}
    if isinstance(entry, dict):
        name = entry.get("name")
        if not isinstance(name, str) or not name.strip():
            return None
        if mlx:
            apple_name = _alternative(entry.get("alt"), _APPLE)
            if apple_name is not None:
                return {"name": apple_name}
        return {"name": name.strip()}
    return None


def _alternative(alternatives: Any, key: str) -> str | None:
    if not isinstance(alternatives, list):
        return None
    for item in alternatives:
        if not isinstance(item, dict):
            continue
        value = item.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None
