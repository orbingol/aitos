"""Add the provider column to reports.

Revision ID: 0002_report_provider
Revises: 0001_initial
Create Date: 2026-12-06

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_report_provider"
down_revision: str | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "reports",
        sa.Column("provider", sa.String(), nullable=False, server_default=sa.text("'ollama'")),
    )


def downgrade() -> None:
    op.drop_column("reports", "provider")
