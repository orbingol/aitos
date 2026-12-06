"""Prompt template selection and loading."""

from pathlib import Path

import pytest

from aitos.services.errors import PromptError, PromptModelMissingError, PromptNotFoundError
from aitos.services.prompts import (
    PromptBuilder,
    PromptTemplate,
    apply_model_override,
    default_prompts_dir,
    load_prompt,
    resolve_prompt_path,
)

pytestmark = pytest.mark.unit

PROMPTS = Path(__file__).resolve().parents[2] / "src" / "aitos" / "prompts"


@pytest.mark.parametrize(
    ("model", "needle"),
    [
        ("gemma3", "ATS resume analyzer"),
        ("gemma4:26b", "ATS resume analyzer"),
        ("gpt-oss", "commercial Applicant Tracking System"),
        ("gpt-oss:20b", "commercial Applicant Tracking System"),
    ],
)
def test_prompt_follows_the_base_model_name(model: str, needle: str) -> None:
    prompt = PromptBuilder(PROMPTS).build(model, "RESUME TEXT", "JOB TEXT")
    assert needle in prompt
    assert "RESUME TEXT" in prompt
    assert "JOB TEXT" in prompt
    assert "{{RESUME}}" not in prompt


def test_prompt_rereads_a_changed_template(tmp_path: Path) -> None:
    path = tmp_path / "cv-analyzer-default.yaml"
    path.write_text("model: gemma4\nprompt: 'Hello {{RESUME}} {{JD}}'\n", encoding="utf-8")
    builder = PromptBuilder(tmp_path)
    assert builder.build("gemma3", "R", "J") == "Hello R J"
    path.write_text("model: gemma4\nprompt: 'Updated {{RESUME}} {{JD}}'\n", encoding="utf-8")
    assert builder.build("gemma3", "R", "J") == "Updated R J"


def test_prompt_builder_renders_the_loaded_template() -> None:
    built = PromptBuilder(PROMPTS).build("gemma4:31b", "RESUME TEXT", "JOB TEXT")
    loaded = load_prompt(PROMPTS / "cv-analyzer-default.yaml")
    assert built == loaded.render(RESUME="RESUME TEXT", JD="JOB TEXT")


def test_load_prompt_reads_the_shipped_analyzer_template() -> None:
    loaded = load_prompt(PROMPTS / "cv-analyzer-default.yaml")
    assert loaded.path == PROMPTS / "cv-analyzer-default.yaml"
    assert loaded.model == "gemma4"
    assert loaded.tag == "31b"
    assert loaded.full_model == "gemma4:31b"
    assert "{{RESUME}}" in loaded.text
    assert "{{JD}}" in loaded.text


def test_load_prompt_missing_file(tmp_path: Path) -> None:
    missing = tmp_path / "missing.yaml"
    with pytest.raises(PromptNotFoundError, match="missing.yaml"):
        load_prompt(missing)


@pytest.mark.parametrize(
    "body",
    [
        "prompt: hello\n",
        "model: null\nprompt: hello\n",
        "model: ''\nprompt: hello\n",
        "model: '   '\nprompt: hello\n",
    ],
)
def test_load_prompt_missing_model(tmp_path: Path, body: str) -> None:
    path = tmp_path / "bad.yaml"
    path.write_text(body, encoding="utf-8")
    with pytest.raises(PromptModelMissingError):
        load_prompt(path)


def test_load_prompt_rejects_a_missing_prompt_body(tmp_path: Path) -> None:
    path = tmp_path / "empty.yaml"
    path.write_text("model: gemma4\n", encoding="utf-8")
    with pytest.raises(PromptError, match="prompt"):
        load_prompt(path)


def test_load_prompt_defaults_a_missing_tag(tmp_path: Path) -> None:
    path = tmp_path / "no-tag.yaml"
    path.write_text("model: qwen3\nprompt: 'Ask {{JD}}'\n", encoding="utf-8")
    loaded = load_prompt(path)
    assert loaded.tag == "latest"
    assert loaded.full_model == "qwen3:latest"
    assert loaded.text == "Ask {{JD}}"


def test_tag_defaults_to_latest() -> None:
    template = PromptTemplate(path=Path("prompt.yaml"), model="gemma4", text="body")
    assert template.tag == "latest"
    assert template.full_model == "gemma4:latest"


def test_render_replaces_each_key() -> None:
    template = PromptTemplate(
        path=Path("cv-builder-default.yaml"),
        model="gemma4",
        tag="31b",
        text="{{EXAMPLES}}|{{STORY}}|{{TARGET_JD}}|{{EXAMPLES}}|{{UNUSED}}",
    )
    assert template.render(EXAMPLES="cvs", STORY="story", TARGET_JD="job") == "cvs|story|job|cvs|{{UNUSED}}"


@pytest.mark.parametrize(
    ("override", "expected"),
    [
        (None, "gemma4:31b"),
        ("", "gemma4:31b"),
        ("qwen3", "qwen3:latest"),
        ("qwen3:", "qwen3:latest"),
        ("qwen3:35b", "qwen3:35b"),
    ],
)
def test_apply_model_override(override: str | None, expected: str) -> None:
    template = PromptTemplate(path=Path("prompt.yaml"), model="gemma4", tag="31b", text="unused")
    assert apply_model_override(template, override) == expected


def test_resolve_prompt_path_prefers_an_absolute_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    work, prompts = _workspace(tmp_path, monkeypatch)
    absolute = tmp_path / "chosen.yaml"
    _touch(absolute)
    _touch(work / "chosen.yaml")
    _touch(prompts / "chosen.yaml")
    found = resolve_prompt_path(str(absolute), prompts, "default.yaml")
    assert found.resolve() == absolute.resolve()


def test_resolve_prompt_path_prefers_the_working_directory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    work, prompts = _workspace(tmp_path, monkeypatch)
    _touch(work / "local.yaml")
    _touch(prompts / "local.yaml")
    found = resolve_prompt_path("local.yaml", prompts, "default.yaml")
    assert found.resolve() == (work / "local.yaml").resolve()
    assert found.resolve() != (prompts / "local.yaml").resolve()


def test_resolve_prompt_path_uses_the_prompts_directory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _work, prompts = _workspace(tmp_path, monkeypatch)
    _touch(prompts / "bundled.yaml")
    found = resolve_prompt_path("bundled.yaml", prompts, "default.yaml")
    assert found.resolve() == (prompts / "bundled.yaml").resolve()


def test_resolve_prompt_path_keeps_a_relative_subdirectory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _work, prompts = _workspace(tmp_path, monkeypatch)
    _touch(prompts / "custom" / "mine.yaml")
    found = resolve_prompt_path("custom/mine.yaml", prompts, "default.yaml")
    assert found.resolve() == (prompts / "custom" / "mine.yaml").resolve()


def test_resolve_prompt_path_uses_the_default_name(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _work, prompts = _workspace(tmp_path, monkeypatch)
    _touch(prompts / "cv-analyzer-default.yaml")
    found = resolve_prompt_path(None, prompts, "cv-analyzer-default.yaml")
    assert found.resolve() == (prompts / "cv-analyzer-default.yaml").resolve()


def test_resolve_prompt_path_missing_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _work, prompts = _workspace(tmp_path, monkeypatch)
    with pytest.raises(PromptNotFoundError, match="missing.yaml"):
        resolve_prompt_path("missing.yaml", prompts, "also-missing.yaml")


def test_resolve_prompt_path_missing_absolute_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    work, prompts = _workspace(tmp_path, monkeypatch)
    _touch(work / "gone.yaml")
    _touch(prompts / "gone.yaml")
    missing = tmp_path / "absent" / "gone.yaml"
    with pytest.raises(PromptNotFoundError, match="gone.yaml"):
        resolve_prompt_path(str(missing), prompts, "default.yaml")


def test_default_prompts_dir_reads_packaged_prompts() -> None:
    path = default_prompts_dir()
    assert path.name == "prompts"
    assert (path / "cv-analyzer-default.yaml").is_file()
    assert (path / "cv-builder-default.yaml").is_file()


def _workspace(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    work = tmp_path / "work"
    prompts = tmp_path / "prompts"
    work.mkdir()
    prompts.mkdir()
    monkeypatch.chdir(work)
    return work, prompts


def _touch(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("model: fixture\nprompt: fixture\n", encoding="utf-8")
