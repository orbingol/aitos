"""Recommended Ollama model tags from the prompt catalog."""

from pathlib import Path
from typing import Any

from aitos.utilities.yaml_io import load_yaml


class ModelCatalog:
    """Read ``recommended-models.yaml``."""

    def __init__(self, prompts_dir: Path) -> None:
        self._path = prompts_dir / "recommended-models.yaml"

    def recommended(self) -> list[dict[str, str]]:
        if not self._path.is_file():
            return []
        parsed = load_yaml(self._path)
        models = parsed.get("models")
        if not isinstance(models, list):
            return []
        return [item for item in (_normalize(entry) for entry in models) if item is not None]


def _normalize(entry: Any) -> dict[str, str] | None:
    if isinstance(entry, str) and entry.strip():
        return {"name": entry.strip()}
    if isinstance(entry, dict):
        name = entry.get("name")
        if isinstance(name, str) and name.strip():
            return {"name": name.strip()}
    return None
