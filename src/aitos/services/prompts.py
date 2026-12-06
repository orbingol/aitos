"""Load and render the YAML prompt templates."""

from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path

from aitos.services.errors import PromptError, PromptModelMissingError, PromptNotFoundError
from aitos.utilities.yaml_io import load_yaml

_PROMPT_FILE_BY_MODEL = {
    "gpt-oss": "cv-analyzer-gpt-oss.yaml",
}
_DEFAULT_PROMPT_FILE = "cv-analyzer-default.yaml"


@dataclass(frozen=True, kw_only=True)
class PromptTemplate:
    """One YAML prompt and the model it names.

    ``tag`` defaults to ``latest``. ``full_model`` is ``model:tag``.
    """

    path: Path
    model: str
    tag: str = "latest"
    text: str

    @property
    def full_model(self) -> str:
        """Return ``model:tag``."""

        return f"{self.model}:{self.tag}"

    def render(self, **values: str) -> str:
        """Replace each ``{{KEY}}`` with the value passed under that key."""

        rendered = self.text
        for key, value in values.items():
            rendered = rendered.replace("{{" + key + "}}", value)
        return rendered


def load_prompt(path: Path) -> PromptTemplate:
    """Read a prompt YAML file.

    Raises ``PromptNotFoundError`` when the file is missing and
    ``PromptModelMissingError`` when it does not name a model. The ``prompt``
    text is kept as written, including a trailing newline from a block scalar.
    """

    if not path.is_file():
        raise PromptNotFoundError(f"Prompt file not found: {path}")
    parsed = load_yaml(path)
    model = _nonempty_str(parsed.get("model"))
    if model is None:
        raise PromptModelMissingError(f"Prompt file must define a model: {path}")
    text = parsed.get("prompt")
    if not isinstance(text, str) or not text:
        raise PromptError(f"Prompt file {path} must contain a string 'prompt' field")
    return PromptTemplate(path=path, model=model, tag=_nonempty_str(parsed.get("tag")) or "latest", text=text)


def resolve_prompt_path(name_or_path: str | None, prompts_dir: Path, default: str) -> Path:
    """Find a prompt file.

    None or an empty name uses ``default``. The search tries an absolute path,
    then the same path relative to the working directory, then ``prompts_dir / name``.
    """

    raw = name_or_path if name_or_path else default
    requested = Path(raw)
    candidates: list[Path] = []
    if requested.is_absolute():
        candidates.append(requested)
    else:
        candidates.append(Path.cwd() / requested)
    packaged = prompts_dir / requested
    if packaged not in candidates:
        candidates.append(packaged)
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise PromptNotFoundError(f"Prompt file not found: {raw}")


def apply_model_override(template: PromptTemplate, override: str | None) -> str:
    """Return the model id to run.

    None and an empty string keep ``template.full_model``. A bare name, or a name
    with an empty tag, uses ``latest``. A value that already has a tag is kept.
    """

    if not override:
        return template.full_model
    name, separator, tag = override.partition(":")
    if not separator or not tag:
        return f"{name}:latest"
    return override


def default_prompts_dir() -> Path:
    """Return the prompts directory packaged with ``aitos``."""

    return Path(str(files("aitos") / "prompts"))


class PromptBuilder:
    """Fill ``{{RESUME}}`` and ``{{JD}}`` in the template for a model."""

    def __init__(self, prompts_dir: Path) -> None:
        self._dir = prompts_dir

    def build(self, model: str, resume_text: str, jd_text: str) -> str:
        template = load_prompt(self._dir / self._file_for(model))
        return template.render(RESUME=resume_text, JD=jd_text)

    def _file_for(self, model: str) -> str:
        base_name = model.split(":", 1)[0]
        return _PROMPT_FILE_BY_MODEL.get(base_name, _DEFAULT_PROMPT_FILE)


def _nonempty_str(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    stripped = value.strip()
    if not stripped:
        return None
    return stripped
