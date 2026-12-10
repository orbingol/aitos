"""Serve command and setup flag wiring."""

import builtins
import re
import sqlite3
from pathlib import Path

import pytest
from typer.testing import CliRunner

from aitos.cli.app import app

pytestmark = pytest.mark.unit

_RUNNER = CliRunner()
_INSTALL = "The API dependencies are not installed. Install them with: pip install 'aitos[server]'"


def _run(*args: str):
    return _RUNNER.invoke(app, list(args))


def _plain(text: str) -> str:
    """Drop ANSI color so help assertions see the flag names."""

    return re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", text)


def _isolate(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("UPLOADS_DIR", str(tmp_path / "uploads"))
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{tmp_path / 'aitos.db'}")
    monkeypatch.setenv("AITOS_HOME", str(tmp_path / "aitos-home"))


def _ready(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _isolate(monkeypatch, tmp_path)
    from aitos.cli.database import create_database
    from aitos.config import Settings

    create_database(Settings())


def test_serve_uses_the_app_object_by_default(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _ready(monkeypatch, tmp_path)
    import uvicorn

    from aitos.main import app as api_app

    calls: dict[str, object] = {}

    def fake_run(target: object, *, host: str, port: int, reload: bool) -> None:
        calls["target"] = target
        calls["host"] = host
        calls["port"] = port
        calls["reload"] = reload

    monkeypatch.setattr(uvicorn, "run", fake_run)

    result = _run("serve")

    assert result.exit_code == 0
    assert calls == {"target": api_app, "host": "0.0.0.0", "port": 3000, "reload": False}


def test_serve_reload_uses_the_import_string(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _ready(monkeypatch, tmp_path)
    import uvicorn

    calls: dict[str, object] = {}

    def fake_run(target: object, *, host: str, port: int, reload: bool) -> None:
        calls["target"] = target
        calls["host"] = host
        calls["port"] = port
        calls["reload"] = reload

    monkeypatch.setattr(uvicorn, "run", fake_run)

    result = _run("serve", "--host", "127.0.0.1", "--port", "4000", "--reload")

    assert result.exit_code == 0
    assert calls == {
        "target": "aitos.main:app",
        "host": "127.0.0.1",
        "port": 4000,
        "reload": True,
    }


def test_serve_without_the_server_extra_exits_with_the_install_message(monkeypatch: pytest.MonkeyPatch) -> None:
    called = False

    def fake_run(*args: object, **kwargs: object) -> None:
        nonlocal called
        called = True
        raise AssertionError("uvicorn.run should not be called")

    try:
        import uvicorn
    except ImportError:
        pass
    else:
        monkeypatch.setattr(uvicorn, "run", fake_run)

    real_import = builtins.__import__

    def blocked(name: str, *args: object, **kwargs: object) -> object:
        if name == "uvicorn" or name == "aitos.main":
            raise ModuleNotFoundError(name)
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", blocked)

    result = _run("serve")

    assert result.exit_code == 1
    assert result.stderr.strip() == _INSTALL
    assert called is False


def test_serve_without_the_api_package_exits_with_the_install_message(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _ready(monkeypatch, tmp_path)
    real_import = builtins.__import__

    def blocked(name: str, *args: object, **kwargs: object) -> object:
        if name == "aitos.main":
            raise ModuleNotFoundError("fastapi")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", blocked)

    result = _run("serve")

    assert result.exit_code == 1
    assert result.stderr.strip() == _INSTALL


def test_serve_refuses_a_missing_database(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _isolate(monkeypatch, tmp_path)
    database = tmp_path / "aitos.db"

    result = _run("serve")

    assert result.exit_code == 1
    assert f"Database does not exist at {database}" in result.stderr
    assert "aitos db create" in result.stderr
    assert database.exists() is False


def test_serve_without_the_database_package_exits_with_the_install_message(monkeypatch: pytest.MonkeyPatch) -> None:
    real_import = builtins.__import__

    def blocked(name: str, *args: object, **kwargs: object) -> object:
        if name == "aitos.cli.database":
            raise ModuleNotFoundError(name)
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", blocked)

    result = _run("serve")

    assert result.exit_code == 1
    assert result.stderr.strip() == _INSTALL


def test_serve_refuses_an_outdated_schema(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _ready(monkeypatch, tmp_path)
    database = tmp_path / "aitos.db"
    with sqlite3.connect(database) as connection:
        connection.execute("update alembic_version set version_num = '0001_initial'")

    result = _run("serve")

    assert result.exit_code == 1
    assert "is at 0001_initial" in result.stderr
    assert "aitos db upgrade" in result.stderr
    assert "0002_report_provider" in result.stderr


def test_serve_help() -> None:
    result = _run("serve", "--help")

    help_text = _plain(result.stdout)
    assert result.exit_code == 0
    assert "Usage" in help_text
    assert "--reload" in help_text


def test_setup_delegates_to_setup_command(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[bool, bool, list[str] | None]] = []

    def setup_command(check: bool = False, yes: bool = False, models: list[str] | None = None) -> None:
        calls.append((check, yes, models))

    monkeypatch.setattr("aitos.cli.app.setup_command", setup_command)

    flagged = _run("setup", "--check", "--yes", "--model", "gemma4", "--model", "qwen")
    plain = _run("setup")

    assert flagged.exit_code == 0
    assert plain.exit_code == 0
    assert calls == [(True, True, ["gemma4", "qwen"]), (False, False, None)]
