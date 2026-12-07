"""Create and inspect the API database from the packaged Alembic revisions.

``aitos db create`` makes the database and applies the packaged revisions.
``aitos db upgrade`` applies those revisions to a database that already
exists. ``aitos db check`` and ``aitos serve`` report a missing file or an
outdated schema without changing it. The container entrypoint runs Alembic
before it starts the server.
"""

from dataclasses import dataclass
from enum import StrEnum
from importlib.resources import files
from pathlib import Path

from sqlalchemy.engine import make_url

from aitos.config import Settings, sync_database_url


class DatabaseOperationError(Exception):
    """The database could not be created or migrated."""


class DatabaseStatus(StrEnum):
    """How the database compares with the packaged revisions."""

    MISSING = "missing"
    UNINITIALIZED = "uninitialized"
    OUTDATED = "outdated"
    CURRENT = "current"
    UNAVAILABLE = "unavailable"


@dataclass(frozen=True)
class DatabaseReport:
    """Result of comparing the database with the packaged revisions.

    Attributes:
        status: Whether the database is missing, unread, or at a revision.
        location: SQLite path, or the URL with the password hidden.
        current: Revision ids recorded in the database. Empty when there are none.
        head: Revision ids the packaged migrations expect.
        detail: Driver error when the database could not be read.
    """

    status: DatabaseStatus
    location: str
    current: tuple[str, ...]
    head: tuple[str, ...]
    detail: str

    @property
    def ready(self) -> bool:
        """Whether ``aitos serve`` can use this database."""
        return self.status is DatabaseStatus.CURRENT

    def message(self) -> str:
        """Return the status line for the CLI.

        Returns:
            The sentence ``aitos db check`` prints. A missing database names
            ``aitos db create``. An outdated schema names ``aitos db upgrade``.
        """
        if self.status is DatabaseStatus.MISSING:
            return f"Database does not exist at {self.location}. Run `aitos db create` to create it."
        if self.status is DatabaseStatus.UNINITIALIZED:
            return f"Database at {self.location} has no schema. Run `aitos db create` to initialize it."
        if self.status is DatabaseStatus.OUTDATED:
            current = ", ".join(self.current) or "none"
            expected = ", ".join(self.head)
            return f"Database schema at {self.location} is at {current}; the packaged migrations expect {expected}. Run `aitos db upgrade` to migrate it."
        if self.status is DatabaseStatus.UNAVAILABLE:
            return f"Database at {self.location} could not be opened: {self.detail}"
        return f"Database schema is current ({', '.join(self.current)})."


def inspect_database(settings: Settings) -> DatabaseReport:
    """Compare the database with the packaged revisions without creating it.

    A missing SQLite file is reported as missing. Opening the file is what
    would create it, so that path is not opened.

    Args:
        settings: Process configuration. ``database_url`` is the database to read.

    Returns:
        The comparison. ``ready`` is true only when the schema is current.
    """
    location = _location(settings.database_url)
    head = _script_heads()
    path = _sqlite_path(settings.database_url)
    if path is not None and not path.is_file():
        return DatabaseReport(DatabaseStatus.MISSING, location, (), head, "")
    try:
        current = _applied_revisions(settings.database_url)
    except Exception as exc:
        return DatabaseReport(DatabaseStatus.UNAVAILABLE, location, (), head, str(exc))
    if not current:
        status = DatabaseStatus.UNINITIALIZED
    elif set(current) != set(head):
        status = DatabaseStatus.OUTDATED
    else:
        status = DatabaseStatus.CURRENT
    return DatabaseReport(status, location, current, head, "")


def create_database(settings: Settings, *, force: bool = False) -> DatabaseReport:
    """Create the database and apply the packaged revisions.

    Args:
        settings: Process configuration. ``database_url`` is the database to create.
        force: When true, delete an existing SQLite file before creating it.

    Returns:
        The report after creation. The schema is current.

    Raises:
        DatabaseOperationError: The database already exists and ``force`` is
            false, the URL is not a SQLite file, the file could not be removed,
            or the schema is still not current afterwards.
    """
    report = inspect_database(settings)
    if report.status is not DatabaseStatus.MISSING and not force:
        if report.status is DatabaseStatus.OUTDATED:
            raise DatabaseOperationError(f"Database already exists at {report.location}. Run `aitos db upgrade` to migrate it, or pass --force to replace it.")
        if report.status is DatabaseStatus.UNAVAILABLE:
            raise DatabaseOperationError(f"{report.message()} Pass --force to replace it.")
        raise DatabaseOperationError(f"Database already exists at {report.location}. Pass --force to replace it.")
    if force:
        _remove_sqlite_file(settings)
    return _apply_revisions(settings)


def upgrade_database(settings: Settings) -> DatabaseReport:
    """Apply the packaged revisions to an existing database.

    Args:
        settings: Process configuration. ``database_url`` is the database to migrate.

    Returns:
        The report after the upgrade. The schema is current.

    Raises:
        DatabaseOperationError: The database does not exist, Alembic could not
            apply the revisions, or the schema is still not current afterwards.
    """
    report = inspect_database(settings)
    if report.status in {DatabaseStatus.MISSING, DatabaseStatus.UNINITIALIZED, DatabaseStatus.UNAVAILABLE}:
        raise DatabaseOperationError(report.message())
    if report.ready:
        return report
    return _apply_revisions(settings)


def _apply_revisions(settings: Settings) -> DatabaseReport:
    """Apply the packaged revisions and return the resulting report.

    Args:
        settings: Process configuration. ``database_url`` is the database to migrate.

    Returns:
        The report after Alembic reaches head.

    Raises:
        DatabaseOperationError: Alembic could not apply the revisions, or the
            schema is still not current afterwards.
    """
    path = _sqlite_path(settings.database_url)
    if path is not None:
        path.parent.mkdir(parents=True, exist_ok=True)
    try:
        _alembic_upgrade(settings.database_url)
    except Exception as exc:
        raise DatabaseOperationError(f"Database upgrade failed: {exc}") from exc
    report = inspect_database(settings)
    if not report.ready:
        raise DatabaseOperationError(report.message())
    return report


def _remove_sqlite_file(settings: Settings) -> None:
    """Delete the SQLite file named by ``settings``.

    Args:
        settings: Process configuration. ``database_url`` names the file.

    Raises:
        DatabaseOperationError: The URL is not a SQLite file, or the file could
            not be removed.
    """
    path = _sqlite_path(settings.database_url)
    if path is None:
        raise DatabaseOperationError("--force replaces a SQLite file. This database URL is not a SQLite file.")
    try:
        path.unlink(missing_ok=True)
    except OSError as exc:
        raise DatabaseOperationError(f"Could not remove {path}: {exc}") from exc


def _sqlite_path(database_url: str) -> Path | None:
    """Return the SQLite file path, or none for other databases and ``:memory:``.

    Args:
        database_url: SQLAlchemy URL, including an async SQLite driver.

    Returns:
        The file path, relative or absolute. None when the URL has no file.
    """
    parsed = make_url(sync_database_url(database_url))
    if parsed.drivername != "sqlite" or not parsed.database or parsed.database == ":memory:":
        return None
    return Path(parsed.database)


def _location(database_url: str) -> str:
    """Return the path or URL to show in a status line.

    Args:
        database_url: SQLAlchemy URL, including an async SQLite driver.

    Returns:
        The SQLite path, or the URL with the password hidden.
    """
    path = _sqlite_path(database_url)
    if path is not None:
        return str(path)
    return make_url(database_url).render_as_string(hide_password=True)


def _migrations_path() -> str:
    """Return the packaged Alembic script directory."""
    return str(files("aitos").joinpath("migrations"))


def _script_heads() -> tuple[str, ...]:
    """Return the revision ids the packaged migrations expect."""
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    config = Config()
    config.set_main_option("script_location", _migrations_path())
    return tuple(ScriptDirectory.from_config(config).get_heads())


def _applied_revisions(database_url: str) -> tuple[str, ...]:
    """Return the revision ids recorded in the database.

    Args:
        database_url: SQLAlchemy URL of an existing database.

    Returns:
        The current heads. Empty when the database has no Alembic version.
    """
    from alembic.runtime.migration import MigrationContext
    from sqlalchemy import create_engine

    engine = create_engine(sync_database_url(database_url))
    try:
        with engine.connect() as connection:
            context = MigrationContext.configure(connection)
            return tuple(context.get_current_heads())
    finally:
        engine.dispose()


def _alembic_upgrade(database_url: str) -> None:
    """Apply the packaged revisions to head.

    Args:
        database_url: SQLAlchemy URL to migrate. ``migrations/env.py`` reads the
            same URL from ``Settings``.
    """
    from alembic import command
    from alembic.config import Config

    config = Config()
    config.set_main_option("script_location", _migrations_path())
    config.set_main_option("sqlalchemy.url", sync_database_url(database_url).replace("%", "%%"))
    command.upgrade(config, "head")
