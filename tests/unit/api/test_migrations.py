"""Alembic upgrades from an empty database and from the initial schema."""

import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

_ROOT = Path(__file__).resolve().parents[3]


def _alembic(*args: str, database: Path) -> None:
    environment = os.environ.copy()
    environment["DATABASE_URL"] = f"sqlite+aiosqlite:///{database}"
    subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        check=True,
        cwd=_ROOT,
        env=environment,
    )


def test_empty_database_upgrades_to_head(tmp_path: Path) -> None:
    database = tmp_path / "empty.db"
    _alembic("upgrade", "head", database=database)
    with sqlite3.connect(database) as connection:
        tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        version = connection.execute("SELECT version_num FROM alembic_version").fetchone()
        columns = {row[1] for row in connection.execute("PRAGMA table_info(reports)")}
    assert {"resumes", "job_descriptions", "reports", "alembic_version"} <= tables
    assert version == ("0002_report_provider",)
    assert "provider" in columns


def test_existing_reports_survive_the_provider_upgrade(tmp_path: Path) -> None:
    database = tmp_path / "legacy.db"
    _alembic("upgrade", "0001_initial", database=database)
    with sqlite3.connect(database) as connection:
        connection.execute(
            "INSERT INTO resumes (id, filename, content, created_at) VALUES (?, ?, ?, ?)",
            ("r1", "a.pdf", "resume text", "2026-01-01 00:00:00"),
        )
        connection.execute(
            "INSERT INTO job_descriptions (id, title, content, created_at) VALUES (?, ?, ?, ?)",
            ("j1", "Engineer", "python", "2026-01-01 00:00:00"),
        )
        connection.execute(
            """
            INSERT INTO reports (
                id, model, json_report, human_report, created_at, updated_at, resume_id, job_description_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            ("rep1", "gemma", "{}", "notes", "2026-01-01 00:00:00", "2026-01-01 00:00:00", "r1", "j1"),
        )
    _alembic("upgrade", "head", database=database)
    with sqlite3.connect(database) as connection:
        report = connection.execute("SELECT id, model, json_report, human_report, resume_id, job_description_id, provider FROM reports").fetchone()
        resume = connection.execute("SELECT filename, content FROM resumes").fetchone()
        job = connection.execute("SELECT title, content FROM job_descriptions").fetchone()
    assert report == ("rep1", "gemma", "{}", "notes", "r1", "j1", "ollama")
    assert resume == ("a.pdf", "resume text")
    assert job == ("Engineer", "python")
