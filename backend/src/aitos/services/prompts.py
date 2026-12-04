"""Load and render the YAML prompt templates."""

from pathlib import Path

from aitos.utilities.yaml_io import load_yaml

_PROMPT_FILE_BY_MODEL = {
    "gpt-oss": "cv-analyzer-gpt-oss.yaml",
}
_DEFAULT_PROMPT_FILE = "cv-analyzer-default.yaml"


class PromptBuilder:
    """Fill ``{{RESUME}}`` and ``{{JD}}`` in the template for a model."""

    def __init__(self, prompts_dir: Path) -> None:
        self._dir = prompts_dir
        self._cache: dict[str, str] = {}

    def build(self, model: str, resume_text: str, jd_text: str) -> str:
        template = self._template(self._file_for(model))
        return template.replace("{{RESUME}}", resume_text).replace("{{JD}}", jd_text)

    def _file_for(self, model: str) -> str:
        base_name = model.split(":", 1)[0]
        return _PROMPT_FILE_BY_MODEL.get(base_name, _DEFAULT_PROMPT_FILE)

    def _template(self, file_name: str) -> str:
        cached = self._cache.get(file_name)
        if cached is not None:
            return cached
        path = self._dir / file_name
        if not path.is_file():
            raise FileNotFoundError(f"Prompt file not found: {path}")
        parsed = load_yaml(path)
        template = parsed.get("prompt")
        if not isinstance(template, str) or not template:
            raise ValueError(f"Prompt file {path} must contain a string 'prompt' field")
        self._cache[file_name] = template
        return template
