"""SQLAlchemy declarative base.

``Resume``, ``JobDescription``, and ``Report`` subclass ``Base``. Alembic uses
this metadata when it creates or migrates the SQLite tables those models map.
"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base class for persisted models."""
