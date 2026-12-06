"""Recommended Ollama model tags from the prompt catalog."""

from pathlib import Path
from typing import Any

from aitos.utilities.yaml_io import load_yaml

_APPLE = "apple"


class ModelCatalog:
    """Read ``recommended-models.yaml``.

    When ``mlx`` is true, the first ``apple`` tag in an entry's ``alt`` list
    replaces ``name``. Other alternatives stay unused until a selector exists
    for them. Entries without an Apple tag keep their standard name.
    """

    def __init__(self, prompts_dir: Path, mlx: bool = False) -> None:
        self._path = prompts_dir / "recommended-models.yaml"
        self._mlx = mlx

    def recommended(self) -> list[dict[str, str]]:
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
