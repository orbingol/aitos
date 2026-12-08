"""Builder command cases ported from the bash CLI runner."""

import asyncio
import re
from dataclasses import dataclass
from datetime import datetime
from importlib.metadata import version
from pathlib import Path

import pytest
from typer.testing import CliRunner

from aitos.cli.app import _ReportingExtractor, app
from aitos.services.errors import UnsupportedFileError
from tests._fixtures.texts import JOB_TEXT, RESUME_TEXT

pytestmark = pytest.mark.unit

_RUNNER = CliRunner()
_CV_TEXT = "Generated CV output body.\n"
_UNSUPPORTED = "Unsupported file type: unsupported. Enable Tika or upload PDF/DOCX."
_SETTINGS_ENV = (
    "BACKEND_PORT",
    "DATABASE_URL",
    "UPLOADS_DIR",
    "TIKA_ENABLE",
    "TIKA_URL",
    "TIKA_TIMEOUT_MS",
    "OLLAMA_URL",
    "OLLAMA_MLX",
    "OPENAI_COMPAT_URL",
    "OPENAI_COMPAT_LABEL",
    "OPENAI_COMPAT_REMOTE",
    "OPENAI_COMPAT_API_KEY_FILE",
    "LLM_TIMEOUT_S",
    "AITOS_PROMPTS_DIR",
    "PROMPTS_DIR",
    "OPENAPI_PATH",
    "SWAGGER_UI_VERSION",
)


class ScriptedOllama:
    """Stand-in whose generate returns one string or raises one error."""

    def __init__(self, result: str | Exception) -> None:
        self._result = result
        self.generated: list[tuple[str, str]] = []

    async def generate(self, model: str, prompt: str) -> str:
        self.generated.append((model, prompt))
        if isinstance(self._result, Exception):
            raise self._result
        return self._result

    async def aclose(self) -> None:
        return None


class OfflineTika:
    """Tika stand-in that is down, so auto mode uses the local reader."""

    def __init__(self, base_url: str, timeout_ms: int) -> None:
        self.base_url = base_url
        self.timeout_ms = timeout_ms

    async def healthy(self) -> bool:
        return False

    async def extract_text(self, data: bytes) -> str:
        raise AssertionError("Tika should not be called")

    async def aclose(self) -> None:
        return None


class _FrozenDateTime(datetime):
    """Local timestamp used for the default CV filename."""

    @classmethod
    def now(cls, tz: object = None) -> "_FrozenDateTime":
        return cls(2026, 12, 6, 15, 30, 45)


@dataclass
class CliHarness:
    """Isolated workspace and the Ollama stand-in the command calls."""

    work: Path
    ollama: ScriptedOllama


def _builder_yaml(model: str) -> str:
    return (
        'last_update: "2026-04-06T00:00:00Z"\n'
        f"model: {model}\n"
        "tag: latest\n"
        "prompt: |\n"
        "  BUILD TEST\n"
        "  Examples: {{EXAMPLES}}\n"
        "  Target: {{TARGET_JD}}\n"
        "  Story: {{STORY}}\n"
    )


def _run(*args: str):
    return _RUNNER.invoke(app, list(args))


def _plain(text: str) -> str:
    """Drop ANSI color so help assertions see the flag names."""

    return re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", text)


def _pair_dir(work: Path) -> tuple[Path, Path]:
    data = work / "builder-data"
    data.mkdir()
    (data / "cv1.txt").write_text(RESUME_TEXT, encoding="utf-8")
    (data / "job1.txt").write_text(JOB_TEXT, encoding="utf-8")
    target = work / "target-job.txt"
    target.write_text(JOB_TEXT, encoding="utf-8")
    return data, target


@pytest.fixture
def cli_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> CliHarness:
    work = tmp_path / "work"
    work.mkdir()
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.chdir(work)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("AITOS_HOME", str(tmp_path / "aitos-home"))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    for name in _SETTINGS_ENV:
        monkeypatch.delenv(name, raising=False)
    ollama = ScriptedOllama(_CV_TEXT)

    monkeypatch.setattr("aitos.cli.app.build_ollama", lambda base_url: ollama)
    monkeypatch.setattr("aitos.cli.app.build_tika_client", OfflineTika)
    return CliHarness(work, ollama)


def test_16_builder_default_prompt(cli_env: CliHarness) -> None:
    data, target = _pair_dir(cli_env.work)

    result = _run("generate", str(data), str(target))

    assert result.exit_code == 0
    assert "Loaded 1 CV+job pair" in result.stdout
    assert "Generating CV with model: gemma4:31b" in result.stdout
    assert "skipping" not in result.stdout
    model, prompt = cli_env.ollama.generated[0]
    assert model == "gemma4:31b"
    assert "John Doe" in prompt
    assert "Extractor (cv1.txt): text" in result.stdout
    assert "Extractor (target-job.txt): text" in result.stdout


def test_17_builder_writes_output_file(cli_env: CliHarness, monkeypatch: pytest.MonkeyPatch) -> None:
    data, target = _pair_dir(cli_env.work)
    monkeypatch.setattr("aitos.cli.app.datetime", _FrozenDateTime)

    result = _run("generate", str(data), str(target))

    output = cli_env.work / "cv_output_2026-12-06_15-30-45.txt"
    assert result.exit_code == 0
    assert output.is_file()
    assert output.read_text(encoding="utf-8") == _CV_TEXT
    assert "Generated CV output body" in output.read_text(encoding="utf-8")
    assert output.name in result.stdout


def test_18_builder_custom_prompt_with_story(cli_env: CliHarness, monkeypatch: pytest.MonkeyPatch) -> None:
    data, target = _pair_dir(cli_env.work)
    story = cli_env.work / "builder-story.txt"
    story.write_text("I led the migration.", encoding="utf-8")
    prompts = cli_env.work / "prompts"
    prompts.mkdir()
    (prompts / "test-builder.yaml").write_text(_builder_yaml("test-builder"), encoding="utf-8")
    monkeypatch.setenv("AITOS_PROMPTS_DIR", str(prompts))
    output = cli_env.work / "custom.txt"

    result = _run(
        "generate",
        "--prompt",
        "test-builder.yaml",
        "--story",
        str(story),
        "--output",
        str(output),
        str(data),
        str(target),
    )

    assert result.exit_code == 0
    assert "Story file loaded" in result.stdout
    assert output.read_text(encoding="utf-8") == _CV_TEXT
    model, prompt = cli_env.ollama.generated[0]
    assert model == "test-builder:latest"
    assert "BUILD TEST" in prompt
    assert "I led the migration." in prompt


def test_18a_builder_packaged_prompt_directory(cli_env: CliHarness, monkeypatch: pytest.MonkeyPatch) -> None:
    data, target = _pair_dir(cli_env.work)
    prompts = cli_env.work / "packaged-prompts"
    prompts.mkdir()
    (prompts / "packaged-builder.yaml").write_text(_builder_yaml("test-builder"), encoding="utf-8")
    monkeypatch.setenv("AITOS_PROMPTS_DIR", str(prompts))

    result = _run("generate", "--prompt", "packaged-builder.yaml", str(data), str(target))

    assert result.exit_code == 0
    assert "Generating CV with model: test-builder:latest" in result.stdout
    assert "BUILD TEST" in cli_env.ollama.generated[0][1]


def test_19_builder_missing_story_value() -> None:
    result = _run("generate", "--story")

    assert result.exit_code == 2
    assert result.stderr


def test_20_builder_missing_prompt_value() -> None:
    result = _run("generate", "--prompt")

    assert result.exit_code == 2
    assert result.stderr


def test_21_builder_unknown_option(cli_env: CliHarness) -> None:
    data, target = _pair_dir(cli_env.work)

    result = _run("generate", "--bogus", str(data), str(target))

    assert result.exit_code == 2
    assert result.stderr


def test_22_builder_missing_args() -> None:
    result = _run("generate")

    assert result.exit_code == 2
    assert "Usage" in result.stderr


def test_22a_builder_help() -> None:
    result = _run("generate", "--help")

    help_text = _plain(result.stdout)
    assert result.exit_code == 0
    assert "Usage" in help_text
    assert "--story" in help_text
    assert "{data_dir}" in help_text
    assert "{target_job}" in help_text


def test_22b_builder_version() -> None:
    result = _run("--version")

    assert result.exit_code == 0
    assert version("aitos") in result.stdout


def test_23_builder_missing_story_file(cli_env: CliHarness) -> None:
    data, target = _pair_dir(cli_env.work)
    missing = cli_env.work / "missing-story.txt"

    result = _run("generate", "--story", str(missing), str(data), str(target))

    assert result.exit_code == 1
    assert "Story file not found" in result.stderr
    assert "Story file loaded" not in result.stdout


def test_24_builder_missing_data_dir(cli_env: CliHarness) -> None:
    target = cli_env.work / "target-job.txt"
    target.write_text(JOB_TEXT, encoding="utf-8")

    result = _run("generate", str(cli_env.work / "missing-data"), str(target))

    assert result.exit_code == 1
    assert "Data directory not found" in result.stderr


def test_25_builder_missing_target_job(cli_env: CliHarness) -> None:
    data, _target = _pair_dir(cli_env.work)

    result = _run("generate", str(data), str(cli_env.work / "missing-target.txt"))

    assert result.exit_code == 1
    assert "Target job description file not found" in result.stderr


def test_26_builder_no_pairs_found(cli_env: CliHarness) -> None:
    empty = cli_env.work / "empty-data"
    empty.mkdir()
    target = cli_env.work / "target-job.txt"
    target.write_text(JOB_TEXT, encoding="utf-8")

    result = _run("generate", str(empty), str(target))

    assert result.exit_code == 1
    assert "No cv+job pairs found" in result.stderr


def test_27_builder_prompt_file_not_found(cli_env: CliHarness) -> None:
    data, target = _pair_dir(cli_env.work)

    result = _run("generate", "--prompt", "does-not-exist.yaml", str(data), str(target))

    assert result.exit_code == 1
    assert "Prompt file not found" in result.stderr


def test_28_builder_prompt_missing_model(cli_env: CliHarness, monkeypatch: pytest.MonkeyPatch) -> None:
    data, target = _pair_dir(cli_env.work)
    prompts = cli_env.work / "prompts"
    prompts.mkdir()
    (prompts / "invalid-builder-model.yaml").write_text(
        "prompt: |\n  BUILD INVALID MODEL TEST\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("AITOS_PROMPTS_DIR", str(prompts))

    result = _run("generate", "--prompt", "invalid-builder-model.yaml", str(data), str(target))

    assert result.exit_code == 1
    assert "Prompt file must define a model" in result.stderr
    assert "'model' field is missing" not in result.stderr


def test_builder_warns_when_a_job_has_no_cv(cli_env: CliHarness) -> None:
    data = cli_env.work / "builder-data"
    data.mkdir()
    (data / "job1.txt").write_text(JOB_TEXT, encoding="utf-8")
    (data / "cv2.txt").write_text(RESUME_TEXT, encoding="utf-8")
    (data / "job2.txt").write_text(JOB_TEXT, encoding="utf-8")
    target = cli_env.work / "target-job.txt"
    target.write_text(JOB_TEXT, encoding="utf-8")

    result = _run("generate", str(data), str(target))

    assert result.exit_code == 0
    assert "job1.txt found but no matching cv1.pdf/docx/txt — skipping" in result.stdout
    assert "Loaded 1 CV+job pair" in result.stdout
    assert "Extractor (cv2.txt): text" in result.stdout


def test_reporting_extractor_relabels_only_the_target(tmp_path: Path) -> None:
    target = tmp_path / "target.txt"
    other = tmp_path / "cv1.txt"
    target.write_text(JOB_TEXT, encoding="utf-8")
    other.write_text(RESUME_TEXT, encoding="utf-8")

    class Inner:
        async def extract_result(self, _path: Path, original_name: str | None = None) -> str:
            raise UnsupportedFileError("blocked")

    reporter = _ReportingExtractor(Inner(), target)

    async def run() -> None:
        with pytest.raises(UnsupportedFileError, match=r"^blocked$"):
            await reporter.extract(other)
        with pytest.raises(UnsupportedFileError, match=r"^Unsupported target job format: blocked$"):
            await reporter.extract(target)

    asyncio.run(run())


def test_29_builder_target_unsupported_format(cli_env: CliHarness) -> None:
    data, _target = _pair_dir(cli_env.work)
    unsupported = cli_env.work / "target.unsupported"
    unsupported.write_text(JOB_TEXT, encoding="utf-8")

    result = _run("generate", str(data), str(unsupported))

    assert result.exit_code == 1
    assert result.stderr.strip() == f"Unsupported target job format: {_UNSUPPORTED}"


def test_30_builder_ollama_failure(cli_env: CliHarness, monkeypatch: pytest.MonkeyPatch) -> None:
    data, target = _pair_dir(cli_env.work)
    prompts = cli_env.work / "prompts"
    prompts.mkdir()
    (prompts / "fail-builder.yaml").write_text(_builder_yaml("fail-model"), encoding="utf-8")
    monkeypatch.setenv("AITOS_PROMPTS_DIR", str(prompts))
    monkeypatch.setattr(
        "aitos.cli.app.build_ollama",
        lambda base_url: ScriptedOllama(RuntimeError("simulated failure")),
    )

    result = _run("generate", "--prompt", "fail-builder.yaml", str(data), str(target))

    assert result.exit_code == 1
    assert result.stderr.strip() == "simulated failure"
