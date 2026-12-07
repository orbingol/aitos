"""Database check and upgrade commands."""

import sqlite3
from pathlib import Path

import pytest
from typer.testing import CliRunner

from aitos.cli.app import app
from aitos.cli.database import upgrade_database
from aitos.config import Settings

pytestmark = pytest.mark.unit

_RUNNER = CliRunner()
_INSTALL = "The database dependencies are not installed. Install them with: pip install 'aitos[server]'"


def _isolate(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    database = tmp_path / "nested" / "aitos.db"
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{database}")
    return database


def _invoke(*args: str):
    return _RUNNER.invoke(app, list(args))


def test_check_does_not_create_a_missing_database(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    database = _isolate(monkeypatch, tmp_path)

    result = _invoke("db", "check")

    assert result.exit_code == 1
    assert f"Database does not exist at {database}" in result.stderr
    assert "aitos db upgrade" in result.stderr
    assert database.exists() is False


def test_upgrade_creates_the_schema_and_check_reports_it(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    database = _isolate(monkeypatch, tmp_path)

    created = _invoke("db", "upgrade")
    current = _invoke("db", "check")

    assert created.exit_code == 0
    assert "Database schema is current (0001_initial)." in created.stdout
    assert current.exit_code == 0
    assert current.stdout == created.stdout
    with sqlite3.connect(database) as connection:
        revision = connection.execute("select version_num from alembic_version").fetchone()
        tables = {row[0] for row in connection.execute("select name from sqlite_master where type = 'table'")}
    assert revision == ("0001_initial",)
    assert {"resumes", "job_descriptions", "reports"} <= tables


def test_check_reports_an_empty_database(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    database = _isolate(monkeypatch, tmp_path)
    database.parent.mkdir()
    sqlite3.connect(database).close()

    result = _invoke("db", "check")

    assert result.exit_code == 1
    assert f"Database at {database} has no schema." in result.stderr
    assert "aitos db upgrade" in result.stderr


def test_upgrade_migrates_an_outdated_schema(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    database = _isolate(monkeypatch, tmp_path)
    upgrade_database(Settings())
    with sqlite3.connect(database) as connection:
        connection.execute("update alembic_version set version_num = '0000_old'")

    stale = _invoke("db", "check")
    migrated = _invoke("db", "upgrade")

    assert stale.exit_code == 1
    assert "is at 0000_old" in stale.stderr
    assert "expect 0001_initial" in stale.stderr
    assert migrated.exit_code == 1
    assert "Database upgrade failed:" in migrated.stderr
    assert "0000_old" in migrated.stderr


def test_db_commands_without_the_server_extra_exit_with_the_install_message(monkeypatch: pytest.MonkeyPatch) -> None:
    import builtins

    real_import = builtins.__import__

    def blocked(name: str, *args: object, **kwargs: object) -> object:
        if name == "aitos.cli.database":
            raise ModuleNotFoundError(name)
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", blocked)

    check = _invoke("db", "check")
    upgrade = _invoke("db", "upgrade")

    assert check.exit_code == 1
    assert upgrade.exit_code == 1
    assert check.stderr.strip() == _INSTALL
    assert upgrade.stderr.strip() == _INSTALL
