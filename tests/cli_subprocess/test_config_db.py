"""``aitos config`` and ``aitos db`` against a temporary home."""

from __future__ import annotations

import sqlite3

import pytest

from tests.cli_subprocess.support import Workspace

pytestmark = pytest.mark.cli_subprocess


def _offline(workspace: Workspace) -> dict[str, str]:
    return {
        "OLLAMA_URL": "http://127.0.0.1:1",
        "TIKA_URL": "http://127.0.0.1:1",
        "OPENAI_COMPAT_URL": "http://127.0.0.1:1",
        "OPENAI_COMPAT_API_KEY_FILE": workspace.seen(workspace.key_file),
        "LLM_TIMEOUT_S": "2",
        "TIKA_TIMEOUT_MS": "500",
    }


def test_config_show_prints_the_temp_home(workspace: Workspace) -> None:
    result = workspace.run(("config", "show"), env=_offline(workspace), timeout=60)

    config_dir = workspace.seen(workspace.home / "config")
    database = workspace.seen(workspace.home / "data" / "aitos.db")
    assert result.returncode == 0, result.output
    assert f"Config directory: {config_dir}" in result.stdout
    assert f"User env file: {config_dir}/aitos.env (absent)" in result.stdout
    assert f"Database URL: {workspace.database_url()}" in result.stdout
    assert database in result.stdout
    assert "serve and db do not read aitos.env." in result.stdout
    assert not (workspace.home / "config" / "aitos.env").exists()


def test_db_check_does_not_create_a_missing_database(workspace: Workspace) -> None:
    database = workspace.home / "data" / "aitos.db"

    result = workspace.run(("db", "check"), env=_offline(workspace), timeout=60)

    assert result.returncode == 1, result.output
    assert "does not exist" in result.stderr
    assert "aitos db create" in result.stderr
    assert database.exists() is False


def test_db_create_check_and_upgrade(workspace: Workspace) -> None:
    database = workspace.home / "data" / "aitos.db"
    env = _offline(workspace)

    missing = workspace.run(("db", "upgrade"), env=env, timeout=60)
    created = workspace.run(("db", "create", "--yes"), env=env, timeout=60)
    current = workspace.run(("db", "check"), env=env, timeout=60)
    upgraded = workspace.run(("db", "upgrade"), env=env, timeout=60)

    assert missing.returncode == 1, missing.output
    assert "does not exist" in missing.stderr
    assert created.returncode == 0, created.output
    assert "Database schema is current (0002_report_provider)." in created.stdout
    assert current.returncode == 0, current.output
    assert current.stdout == created.stdout
    assert upgraded.returncode == 0, upgraded.output
    assert upgraded.stdout == created.stdout
    with sqlite3.connect(database) as connection:
        revision = connection.execute("select version_num from alembic_version").fetchone()
        tables = {row[0] for row in connection.execute("select name from sqlite_master where type = 'table'")}
    assert revision == ("0002_report_provider",)
    assert {"resumes", "job_descriptions", "reports"} <= tables


def test_analyze_missing_file_exits_1(workspace: Workspace) -> None:
    resume = workspace.root / "inputs" / "missing.pdf"
    job = workspace.root / "inputs" / "missing-job.txt"

    result = workspace.run(("analyze", str(resume), str(job)), env=_offline(workspace), timeout=60)

    assert result.returncode == 1, result.output
    assert "Resume file not found" in result.stderr
    assert workspace.key not in result.output


def test_analyze_unknown_provider_exits_1(workspace: Workspace) -> None:
    from tests._fixtures.texts import write_text_pair

    resume, job = write_text_pair(workspace.root / "inputs")

    result = workspace.run(
        ("analyze", str(resume), str(job), "--provider", "missing-provider"),
        env=_offline(workspace),
        timeout=60,
    )

    assert result.returncode == 1, result.output
    assert "Unknown provider: missing-provider." in result.stderr


def test_analyze_without_arguments_exits_2(workspace: Workspace) -> None:
    result = workspace.run(("analyze",), env=_offline(workspace), timeout=60)

    assert result.returncode == 2, result.output
    assert "Missing argument" in result.output
