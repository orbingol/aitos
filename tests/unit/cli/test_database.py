"""Database check and upgrade commands."""

import re
import sqlite3
from pathlib import Path

import pytest
from typer.testing import CliRunner

from aitos.cli.app import app
from aitos.cli.database import (
    DatabaseOperationError,
    DatabaseStatus,
    _apply_revisions,
    _location,
    _sqlite_path,
    create_database,
    inspect_database,
)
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


def _plain(text: str) -> str:
    """Drop ANSI color so help assertions see the flag names."""

    return re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", text)


def _rewind(database: Path, revision: str, *, drop_provider: bool) -> None:
    """Point alembic_version at ``revision`` and strip later columns when asked.

    ``create_database`` applies head, so a rewind to ``0001_initial`` with
    ``drop_provider`` also drops ``reports.name`` and
    ``job_descriptions.description`` from later revisions.
    """
    with sqlite3.connect(database) as connection:
        connection.execute("update alembic_version set version_num = ?", (revision,))
        if drop_provider:
            connection.execute("alter table reports drop column provider")
            connection.execute("alter table reports drop column name")
            connection.execute("alter table job_descriptions drop column description")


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
    assert "Database schema is current (0004_jd_description)." in created.stdout
    assert current.exit_code == 0
    assert current.stdout == created.stdout
    with sqlite3.connect(database) as connection:
        revision = connection.execute("select version_num from alembic_version").fetchone()
        tables = {row[0] for row in connection.execute("select name from sqlite_master where type = 'table'")}
    assert revision == ("0004_jd_description",)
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
    assert "expect 0004_jd_description" in stale.stderr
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


def test_db_help() -> None:
    result = _invoke("db", "--help")

    text = _plain(result.stdout)
    assert result.exit_code == 0
    assert "Usage" in text
    assert "check" in text
    assert "create" in text
    assert "upgrade" in text


def test_db_check_help() -> None:
    result = _invoke("db", "check", "--help")

    text = _plain(result.stdout)
    assert result.exit_code == 0
    assert "Usage" in text
    assert "schema" in text.lower()


def test_db_create_help() -> None:
    result = _invoke("db", "create", "--help")

    text = _plain(result.stdout)
    assert result.exit_code == 0
    assert "Usage" in text
    assert "--force" in text
    assert "--yes" in text


def test_db_upgrade_help() -> None:
    result = _invoke("db", "upgrade", "--help")

    text = _plain(result.stdout)
    assert result.exit_code == 0
    assert "Usage" in text
    assert "schema" in text.lower()


def test_create_refuses_an_uninitialized_database(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    database = _isolate(monkeypatch, tmp_path)
    database.parent.mkdir()
    sqlite3.connect(database).close()

    result = _invoke("db", "create", "--yes")

    assert result.exit_code == 1
    assert f"Database already exists at {database}" in result.stderr
    assert "--force" in result.stderr
    assert database.is_file()


def test_upgrade_refuses_an_uninitialized_database(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    database = _isolate(monkeypatch, tmp_path)
    database.parent.mkdir()
    sqlite3.connect(database).close()

    result = _invoke("db", "upgrade")

    assert result.exit_code == 1
    assert f"Database at {database} has no schema." in result.stderr
    assert "aitos db create" in result.stderr


def test_create_refuses_an_outdated_database(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    database = _isolate(monkeypatch, tmp_path)
    create_database(Settings())
    _rewind(database, "0001_initial", drop_provider=True)

    result = _invoke("db", "create", "--yes")

    assert result.exit_code == 1
    assert "Run `aitos db upgrade`" in result.stderr
    assert "--force" in result.stderr
    with sqlite3.connect(database) as connection:
        revision = connection.execute("select version_num from alembic_version").fetchone()
        columns = {row[1] for row in connection.execute("pragma table_info(reports)")}
    assert revision == ("0001_initial",)
    assert "provider" not in columns


def test_upgrade_applies_a_packaged_revision(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    database = _isolate(monkeypatch, tmp_path)
    create_database(Settings())
    _rewind(database, "0001_initial", drop_provider=True)

    migrated = _invoke("db", "upgrade")
    again = _invoke("db", "upgrade")

    assert migrated.exit_code == 0
    assert "Database schema is current (0004_jd_description)." in migrated.stdout
    assert again.exit_code == 0
    assert again.stdout == migrated.stdout
    with sqlite3.connect(database) as connection:
        revision = connection.execute("select version_num from alembic_version").fetchone()
        columns = {row[1] for row in connection.execute("pragma table_info(reports)")}
    assert revision == ("0004_jd_description",)
    assert "provider" in columns


def test_upgrade_rejects_a_schema_that_stays_behind(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    database = _isolate(monkeypatch, tmp_path)
    create_database(Settings())
    _rewind(database, "0001_initial", drop_provider=False)
    monkeypatch.setattr("aitos.cli.database._alembic_upgrade", lambda _url: None)

    result = _invoke("db", "upgrade")

    assert result.exit_code == 1
    assert "is at 0001_initial" in result.stderr
    assert "aitos db upgrade" in result.stderr
    with sqlite3.connect(database) as connection:
        revision = connection.execute("select version_num from alembic_version").fetchone()
    assert revision == ("0001_initial",)


def test_check_reports_a_database_that_cannot_be_opened(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    database = _isolate(monkeypatch, tmp_path)
    database.parent.mkdir()
    database.write_bytes(b"not a sqlite database")

    checked = _invoke("db", "check")
    created = _invoke("db", "create", "--yes")
    upgraded = _invoke("db", "upgrade")

    assert checked.exit_code == 1
    assert f"Database at {database} could not be opened:" in checked.stderr
    assert created.exit_code == 1
    assert "could not be opened" in created.stderr
    assert "--force" in created.stderr
    assert upgraded.exit_code == 1
    assert "could not be opened" in upgraded.stderr
    assert database.read_bytes() == b"not a sqlite database"


def test_create_force_reports_a_path_that_cannot_be_removed(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    database = _isolate(monkeypatch, tmp_path)
    database.mkdir(parents=True)

    result = _invoke("db", "create", "--force", "--yes")

    assert result.exit_code == 1
    assert f"Could not remove {database}" in result.stderr
    assert database.is_dir()


def test_create_reports_a_schema_that_still_cannot_be_applied(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    database = _isolate(monkeypatch, tmp_path)

    def refuse(*_args: object, **_kwargs: object) -> None:
        raise DatabaseOperationError("schema could not be applied")

    monkeypatch.setattr("aitos.cli.database.create_database", refuse)

    result = _invoke("db", "create", "--yes")

    assert result.exit_code == 1
    assert result.stderr.strip() == "schema could not be applied"
    assert database.exists() is False


def test_non_sqlite_force_hides_the_password(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    secret = "s3cret-db-DoNotPrint"
    url = f"postgresql://user:{secret}@localhost/aitos"
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DATABASE_URL", url)
    hidden = _location(url)

    assert secret not in hidden
    assert "***" in hidden
    assert _sqlite_path(url) is None
    assert _sqlite_path("sqlite:///:memory:") is None

    with pytest.raises(DatabaseOperationError) as raised:
        create_database(Settings(database_url=url), force=True)

    assert secret not in str(raised.value)
    assert "not a SQLite file" in str(raised.value)


def test_memory_database_has_no_schema_and_no_file(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
    report = inspect_database(Settings())

    assert report.status is DatabaseStatus.UNINITIALIZED
    assert report.ready is False
    assert "memory" in report.location
    assert "has no schema" in report.message()
    assert "s3cret" not in report.message()
    assert list(tmp_path.iterdir()) == []


def test_apply_revisions_does_not_create_a_directory_for_memory(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DATABASE_URL", "sqlite+aiosqlite:///:memory:")

    try:
        report = _apply_revisions(Settings())
    except DatabaseOperationError as exc:
        assert "s3cret" not in str(exc)
    else:
        assert report.ready

    assert list(tmp_path.iterdir()) == []
