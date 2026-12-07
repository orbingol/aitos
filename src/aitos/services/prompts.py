"""Load and render the YAML prompt templates.

The web analysis path uses ``PromptBuilder`` to fill ``{{RESUME}}`` and
``{{JD}}`` before ``Analyzer`` runs. The CLI resolves a template path, loads
it, and may override the model tag, then renders that same text for analyze
or generate.
"""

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

    Args:
        path: Prompt file that was loaded.
        model: Model name from the file, without a tag.
        tag: Image tag. Defaults to ``latest``.
        text: Prompt body, kept as written.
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
        """Replace each ``{{KEY}}`` with the value passed under that key.

        Args:
            values: Placeholder names mapped to the replacement text. The key
                ``RESUME`` replaces ``{{RESUME}}``.

        Returns:
            The template text with each matching placeholder replaced. A
            placeholder with no matching key is left as written, and a key that
            does not appear in the template is ignored.
        """
        rendered = self.text
        for key, value in values.items():
            rendered = rendered.replace("{{" + key + "}}", value)
        return rendered


def load_prompt(path: Path) -> PromptTemplate:
    """Read a prompt YAML file.

    The ``prompt`` text is kept as written, including a trailing newline from a
    block scalar.

    Args:
        path: YAML file to read.

    Returns:
        The loaded template. ``tag`` is ``latest`` when the file omits it or
        leaves it blank.

    Raises:
        PromptNotFoundError: The file is missing.
        PromptModelMissingError: The file does not name a model.
        PromptError: The ``prompt`` field is missing, empty, or not text.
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

    ``None`` or an empty name uses ``default``. The search tries an absolute
    path, then the same path relative to the working directory, then
    ``prompts_dir / name``.

    Args:
        name_or_path: File name or path. ``None`` or an empty string selects
            ``default``.
        prompts_dir: Directory of the packaged prompt files.
        default: Name used when ``name_or_path`` is missing.

    Returns:
        The first existing candidate.

    Raises:
        PromptNotFoundError: No candidate is a file.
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

    ``None`` and an empty string keep ``template.full_model``. A bare name, or a
    name with an empty tag, uses ``latest``. A value that already has a tag is
    kept.

    Args:
        template: Loaded prompt. Its model is used when ``override`` is missing.
        override: Replacement model id. ``None`` or an empty string keeps the
            template model.

    Returns:
        The ``model:tag`` id passed to Ollama.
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
    """Fill ``{{RESUME}}`` and ``{{JD}}`` in the template for a model.

    The name before the first colon selects the file. ``gpt-oss`` uses
    ``cv-analyzer-gpt-oss.yaml``. Every other name uses
    ``cv-analyzer-default.yaml``.

    Args:
        prompts_dir: Directory that holds the packaged YAML templates.
    """

    def __init__(self, prompts_dir: Path) -> None:
        self._dir = prompts_dir

    def build(self, model: str, resume_text: str, jd_text: str) -> str:
        """Return the rendered analyzer prompt for ``model``.

        Args:
            model: Ollama model id, with or without a tag.
            resume_text: Plain resume text placed at ``{{RESUME}}``.
            jd_text: Plain job-description text placed at ``{{JD}}``.

        Returns:
            The template with those two placeholders filled.

        Raises:
            PromptNotFoundError: The selected YAML file is missing.
            PromptModelMissingError: That file does not name a model.
            PromptError: That file has no ``prompt`` text.
        """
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
