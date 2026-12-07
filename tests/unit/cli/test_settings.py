"""CLI settings file and environment priority."""

import os
from pathlib import Path

import pytest

from aitos.cli.paths import database_file, uploads_directory, user_env_file
from aitos.cli.settings import load_cli_settings
from aitos.config import Settings

pytestmark = pytest.mark.unit

_USER_TIKA = "http://user.example/tika"
_USER_OLLAMA = "http://user.example/ollama"
_DOTENV_TIKA = "http://dotenv.example/tika"
_DECOY_TIKA = "http://decoy.example/tika"
_ENV_TIKA = "http://env.example/tika"
_ENV_OLLAMA = "http://env.example/ollama"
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
)


def test_settings_priority_is_user_file_then_dotenv_then_environment(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    work = _prepare(tmp_path, monkeypatch)
    env_file = user_env_file()
    env_file.parent.mkdir(parents=True)
    env_file.write_text(f"TIKA_URL={_USER_TIKA}\nOLLAMA_URL={_USER_OLLAMA}\n", encoding="utf-8")
    (env_file.parent / ".env").write_text(f"TIKA_URL={_DECOY_TIKA}\n", encoding="utf-8")
    (work / ".env").write_text(f"TIKA_URL={_DOTENV_TIKA}\n", encoding="utf-8")

    from_files = load_cli_settings()
    assert from_files.tika_url == _DOTENV_TIKA
    assert from_files.ollama_url == _USER_OLLAMA

    monkeypatch.setenv("TIKA_URL", _ENV_TIKA)
    monkeypatch.setenv("OLLAMA_URL", _ENV_OLLAMA)
    from_environment = load_cli_settings()
    assert from_environment.tika_url == _ENV_TIKA
    assert from_environment.ollama_url == _ENV_OLLAMA


def test_missing_env_files_keep_defaults(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    work = _prepare(tmp_path, monkeypatch)

    settings = load_cli_settings()

    assert settings.tika_url == "http://localhost:9998"
    assert settings.ollama_url == "http://localhost:11434"
    assert not user_env_file().exists()
    assert not (work / ".env").exists()
    assert not user_env_file().parent.exists()


def test_database_and_uploads_stay_in_the_data_directory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _prepare(tmp_path, monkeypatch)

    settings = Settings()
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    moved = Settings()

    assert settings.database_url == f"sqlite+aiosqlite:///{database_file().as_posix()}"
    assert settings.uploads_dir == uploads_directory().as_posix()
    assert moved.database_url == settings.database_url
    assert moved.uploads_dir == settings.uploads_dir
    assert settings.database_url.endswith("/aitos-home/data/aitos.db")


def test_dotenv_overrides_the_database_and_uploads(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    work = _prepare(tmp_path, monkeypatch)
    (work / ".env").write_text(
        "DATABASE_URL=sqlite+aiosqlite:////srv/custom.db\nUPLOADS_DIR=/srv/uploads\n",
        encoding="utf-8",
    )

    settings = Settings()

    assert settings.database_url == "sqlite+aiosqlite:////srv/custom.db"
    assert settings.uploads_dir == "/srv/uploads"
    assert load_cli_settings().database_url == settings.database_url


def _prepare(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    home = tmp_path / "home"
    home.mkdir()
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    monkeypatch.setenv("AITOS_HOME", str(tmp_path / "aitos-home"))
    _clear_settings_env(monkeypatch)
    monkeypatch.chdir(work)
    return work


def _clear_settings_env(monkeypatch: pytest.MonkeyPatch) -> None:
    names = {name.upper() for name in _SETTINGS_ENV}
    for key in list(os.environ):
        if key.upper() in names:
            monkeypatch.delenv(key, raising=False)
