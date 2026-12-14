"""Add the name column to reports.

Revision ID: 0003_report_name
Revises: 0002_report_provider
Create Date: 2026-12-14

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_report_name"
down_revision: str | None = "0002_report_provider"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "reports",
        sa.Column("name", sa.String(), nullable=False, server_default=sa.text("''")),
    )
    connection = op.get_bind()
    rows = connection.execute(sa.text("SELECT id FROM reports ORDER BY created_at ASC")).fetchall()
    for index, (report_id,) in enumerate(rows, start=1):
        connection.execute(
            sa.text("UPDATE reports SET name = :name WHERE id = :id"),
            {"name": f"Report {index}", "id": report_id},
        )


def downgrade() -> None:
    op.drop_column("reports", "name")
