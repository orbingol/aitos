"""Add the description column to job descriptions.

Revision ID: 0004_jd_description
Revises: 0003_report_name
Create Date: 2026-12-14

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_jd_description"
down_revision: str | None = "0003_report_name"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "job_descriptions",
        sa.Column("description", sa.String(), nullable=False, server_default=sa.text("''")),
    )


def downgrade() -> None:
    op.drop_column("job_descriptions", "description")
