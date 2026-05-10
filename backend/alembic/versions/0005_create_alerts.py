"""create alerts

Revision ID: 0005
Revises: 0004
Create Date: 2026-05-10 00:00:04

"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0005"
down_revision: Union[str, None] = "0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "alerts",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("symbol", sa.Text, nullable=False),
        # Enum stored as text + CHECK; readable in SQL, validated at insert,
        # and trivially extended without an ALTER TYPE.
        sa.Column("condition_type", sa.Text, nullable=False),
        sa.Column("threshold", sa.Numeric(18, 4), nullable=False),
        # Only used by percent_change / volume_spike conditions; NULL for
        # absolute price thresholds.
        sa.Column("window_seconds", sa.Integer, nullable=True),
        sa.Column(
            "is_active",
            sa.Boolean,
            nullable=False,
            server_default=sa.text("TRUE"),
        ),
        sa.Column(
            "triggered_at",
            sa.TIMESTAMP(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.text("NOW()"),
        ),
        sa.CheckConstraint(
            "condition_type IN ("
            "'price_above', 'price_below', "
            "'percent_change', 'volume_spike')",
            name="ck_alerts_condition_type",
        ),
    )
    # The evaluator hot-path is "active alerts for symbol X"; this index
    # serves it directly.
    op.create_index(
        "ix_alerts_active_symbol", "alerts", ["symbol", "is_active"]
    )


def downgrade() -> None:
    op.drop_index("ix_alerts_active_symbol", table_name="alerts")
    op.drop_table("alerts")
