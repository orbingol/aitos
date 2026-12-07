"""Database check and upgrade commands."""

import sqlite3
from pathlib import Path

import pytest
from typer.testing import CliRunner

from aitos.cli.app import app
from aitos.cli.database import create_database
from aitos.config import Settings

pytestmark = pytest.mark.unit

_RUNNER = CliRunner()
_INSTALL = "The database dependencies are not installed. Install them with: pip install 'aitos[server]'"


def _isolate(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    database = tmp_path / "nested" / "aitos.db"
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{database}")
    return database


def _invoke(*args: str, input: str | None = None):
    return _RUNNER.invoke(app, list(args), input=input)


def test_check_does_not_create_a_missing_database(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    database = _isolate(monkeypatch, tmp_path)

    result = _invoke("db", "check")

    assert result.exit_code == 1
    assert f"Database does not exist at {database}" in result.stderr
    assert "aitos db create" in result.stderr
    assert database.exists() is False


def test_create_makes_the_schema_and_check_reports_it(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    database = _isolate(monkeypatch, tmp_path)

    created = _invoke("db", "create", "--yes")
    current = _invoke("db", "check")

    assert created.exit_code == 0
    assert "Database schema is current (0002_report_provider)." in created.stdout
    assert current.exit_code == 0
    assert current.stdout == created.stdout
    with sqlite3.connect(database) as connection:
        revision = connection.execute("select version_num from alembic_version").fetchone()
        tables = {row[0] for row in connection.execute("select name from sqlite_master where type = 'table'")}
    assert revision == ("0002_report_provider",)
    assert {"resumes", "job_descriptions", "reports"} <= tables


def test_check_reports_an_empty_database(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    database = _isolate(monkeypatch, tmp_path)
    database.parent.mkdir()
    sqlite3.connect(database).close()

    result = _invoke("db", "check")

    assert result.exit_code == 1
    assert f"Database at {database} has no schema." in result.stderr
    assert "aitos db create" in result.stderr


def test_upgrade_refuses_a_missing_database(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    database = _isolate(monkeypatch, tmp_path)

    result = _invoke("db", "upgrade")

    assert result.exit_code == 1
    assert f"Database does not exist at {database}" in result.stderr
    assert "aitos db create" in result.stderr
    assert database.exists() is False


def test_create_asks_before_creating(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    database = _isolate(monkeypatch, tmp_path)

    declined = _invoke("db", "create", input="n\n")

    assert declined.exit_code == 0
    assert f"Skipped {database}" in declined.stdout
    assert database.exists() is False

    accepted = _invoke("db", "create", input="y\n")

    assert accepted.exit_code == 0
    assert database.is_file()


def test_create_refuses_an_existing_database(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    database = _isolate(monkeypatch, tmp_path)
    create_database(Settings())

    result = _invoke("db", "create", "--yes")

    assert result.exit_code == 1
    assert f"Database already exists at {database}" in result.stderr
    assert "--force" in result.stderr
    assert database.is_file()


def test_create_force_replaces_the_database_after_confirmation(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    database = _isolate(monkeypatch, tmp_path)
    create_database(Settings())
    with sqlite3.connect(database) as connection:
        connection.execute("insert into resumes (id, filename, content, created_at) values ('1', 'a.pdf', 'text', '2026-01-01')")

    declined = _invoke("db", "create", "--force", input="n\n")

    assert declined.exit_code == 0
    assert "Skipped" in declined.stdout
    with sqlite3.connect(database) as connection:
        kept = connection.execute("select count(*) from resumes").fetchone()
    assert kept == (1,)

    replaced = _invoke("db", "create", "--force", "--yes")

    assert replaced.exit_code == 0
    with sqlite3.connect(database) as connection:
        emptied = connection.execute("select count(*) from resumes").fetchone()
    assert emptied == (0,)


def test_upgrade_migrates_an_outdated_schema(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    database = _isolate(monkeypatch, tmp_path)
    create_database(Settings())
    with sqlite3.connect(database) as connection:
        connection.execute("update alembic_version set version_num = '0000_old'")

    stale = _invoke("db", "check")
    migrated = _invoke("db", "upgrade")

    assert stale.exit_code == 1
    assert "is at 0000_old" in stale.stderr
    assert "expect 0002_report_provider" in stale.stderr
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
    created = _invoke("db", "create")
    upgrade = _invoke("db", "upgrade")

    assert check.exit_code == 1
    assert created.exit_code == 1
    assert upgrade.exit_code == 1
    assert check.stderr.strip() == _INSTALL
    assert created.stderr.strip() == _INSTALL
    assert upgrade.stderr.strip() == _INSTALL
