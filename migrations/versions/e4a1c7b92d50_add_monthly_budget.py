"""add monthly budget

Revision ID: e4a1c7b92d50
Revises: 8d07290264a6
Create Date: 2026-11-30 17:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e4a1c7b92d50"
down_revision: str | Sequence[str] | None = "8d07290264a6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "accounts",
        sa.Column("monthly_budget", sa.Numeric(precision=12, scale=2), nullable=True),
    )
    op.add_column(
        "accounts",
        sa.Column("budget_alert_month", sa.String(length=7), nullable=True),
    )
    op.add_column(
        "accounts",
        sa.Column(
            "budget_alert_level", sa.Integer(), server_default="0", nullable=False
        ),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("accounts", "budget_alert_level")
    op.drop_column("accounts", "budget_alert_month")
    op.drop_column("accounts", "monthly_budget")
