"""Alembic migration environment."""

import logging
import sys

from alembic import context
from sqlalchemy import engine_from_config, pool

from aitos.config import Settings, sync_database_url
from aitos.db.base import Base
from aitos.db.models import JobDescription, Report, Resume

_ = (JobDescription, Report, Resume)

_LOG_FORMAT = "%(levelname)-5.5s [%(name)s] %(message)s"


def _configure_logging() -> None:
    """Send Alembic INFO records and WARNING records to stderr."""
    logging.basicConfig(level=logging.WARNING, format=_LOG_FORMAT, stream=sys.stderr)
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
    logging.getLogger("alembic").setLevel(logging.INFO)


config = context.config
_configure_logging()

target_metadata = Base.metadata
database_url = sync_database_url(Settings().database_url)
config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))


def run_migrations_offline() -> None:
    context.configure(
        url=database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    section = config.get_section(config.config_ini_section, {})
    section["sqlalchemy.url"] = database_url
    connectable = engine_from_config(section, prefix="sqlalchemy.", poolclass=pool.NullPool)
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, render_as_batch=True)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
