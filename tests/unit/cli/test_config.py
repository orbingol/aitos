"""Config show command."""

import os
import re
from pathlib import Path

import pytest
from typer.testing import CliRunner

from aitos.cli.app import app

pytestmark = pytest.mark.unit

_RUNNER = CliRunner()
_SECRET = "sk-test-DoNotPrint-91c4"
_SETTINGS_ENV = (
    "BACKEND_PORT",
    "DATABASE_URL",
    "UPLOADS_DIR",
    "TIKA_ENABLE",
    "TIKA_URL",
    "TIKA_TIMEOUT_MS",
    "OLLAMA_URL",
    "OLLAMA_MLX",
    "AITOS_PROMPTS_DIR",
    "PROMPTS_DIR",
    "OPENAPI_PATH",
    "SWAGGER_UI_VERSION",
    "OPENAI_COMPAT_URL",
    "OPENAI_COMPAT_LABEL",
    "OPENAI_COMPAT_REMOTE",
    "OPENAI_COMPAT_API_KEY_FILE",
    "OPENAI_API_KEY",
    "LLM_TIMEOUT_S",
)


def _isolate(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    home = tmp_path / "aitos-home"
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    monkeypatch.setenv("AITOS_HOME", str(home))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    for key in list(os.environ):
        if key.upper() in _SETTINGS_ENV:
            monkeypatch.delenv(key, raising=False)
    return home, work


def _plain(text: str) -> str:
    """Drop ANSI color so help assertions see the command names."""

    return re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", text)


def test_config_help() -> None:
    result = _RUNNER.invoke(app, ["config", "--help"])

    text = _plain(result.stdout)
    assert result.exit_code == 0
    assert "Usage" in text
    assert "show" in text
    assert "aitos.env" in text


def test_config_show_help() -> None:
    result = _RUNNER.invoke(app, ["config", "show", "--help"])

    text = _plain(result.stdout)
    assert result.exit_code == 0
    assert "Usage" in text
    assert "aitos.env" in text
    assert "Exits 0" in text or "exits 0" in text.lower() or "change nothing" in text.lower()


def test_config_show_prints_cli_settings_and_creates_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    home, _work = _isolate(tmp_path, monkeypatch)

    result = _RUNNER.invoke(app, ["config", "show"])

    assert result.exit_code == 0
    assert f"Config directory: {home / 'config'}" in result.stdout
    assert f"User env file: {home / 'config' / 'aitos.env'} (absent)" in result.stdout
    assert f"Data directory: {home / 'data'}" in result.stdout
    assert f"Database URL: sqlite+aiosqlite:///{(home / 'data' / 'aitos.db').as_posix()}" in result.stdout
    assert f"Uploads directory: {(home / 'data' / 'uploads').as_posix()}" in result.stdout
    assert "Tika URL: http://localhost:9998" in result.stdout
    assert "Tika enabled: true" in result.stdout
    assert "Ollama URL: http://localhost:11434" in result.stdout
    assert "Prompts directory:" in result.stdout
    assert "OpenAPI file:" in result.stdout
    assert "serve and db do not read aitos.env." in result.stdout
    assert not home.exists()


def test_config_without_a_subcommand_matches_show(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _isolate(tmp_path, monkeypatch)

    shown = _RUNNER.invoke(app, ["config", "show"])
    implied = _RUNNER.invoke(app, ["config"])

    assert implied.exit_code == 0
    assert implied.stdout == shown.stdout


def test_config_show_reads_the_user_env_file_then_dotenv(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    home, work = _isolate(tmp_path, monkeypatch)
    env_file = home / "config" / "aitos.env"
    env_file.parent.mkdir(parents=True)
    env_file.write_text("TIKA_URL=http://user.example/tika\nOLLAMA_URL=http://user.example/ollama\n", encoding="utf-8")
    (work / ".env").write_text("OLLAMA_URL=http://dotenv.example/ollama\nTIKA_ENABLE=false\n", encoding="utf-8")

    result = _RUNNER.invoke(app, ["config", "show"])

    assert result.exit_code == 0
    assert f"User env file: {env_file} (present)" in result.stdout
    assert "Tika URL: http://user.example/tika" in result.stdout
    assert "Ollama URL: http://dotenv.example/ollama" in result.stdout
    assert "Tika enabled: false" in result.stdout


def test_config_show_does_not_print_a_provider_key(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    home, work = _isolate(tmp_path, monkeypatch)
    key_file = tmp_path / "secrets" / "openai_compat_api_key"
    key_file.parent.mkdir()
    key_file.write_text(f"  {_SECRET}\n", encoding="utf-8")
    monkeypatch.setenv("OPENAI_COMPAT_URL", "http://compat.example/v1")
    monkeypatch.setenv("OPENAI_COMPAT_API_KEY_FILE", str(key_file))
    monkeypatch.setenv("OPENAI_API_KEY", _SECRET)
    (work / ".env").write_text(f"OPENAI_API_KEY={_SECRET}\nOPENAI_COMPAT_URL=http://compat.example/v1\n", encoding="utf-8")

    result = _RUNNER.invoke(app, ["config", "show"])

    combined = result.stdout + result.stderr + caplog.text
    assert result.exit_code == 0
    assert _SECRET not in combined
    assert "Traceback" not in combined
    assert f"Config directory: {home / 'config'}" in result.stdout
    assert key_file.read_text(encoding="utf-8").strip() == _SECRET
