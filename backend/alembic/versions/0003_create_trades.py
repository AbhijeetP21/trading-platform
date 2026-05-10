"""create trades audit table

Revision ID: 0003
Revises: 0002
Create Date: 2026-05-10 00:00:02

"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Trades is the append-only audit log. Positions roll up trades into
    # a single (qty, avg_cost) row; trades preserve the full history so
    # P&L attribution and tax-lot reporting are possible later.
    op.create_table(
        "trades",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "portfolio_id",
            sa.Integer,
            sa.ForeignKey("portfolios.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("symbol", sa.Text, nullable=False),
        sa.Column("side", sa.Text, nullable=False),
        sa.Column("quantity", sa.Numeric(18, 4), nullable=False),
        sa.Column("price", sa.Numeric(18, 4), nullable=False),
        sa.Column(
            "executed_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.text("NOW()"),
        ),
        # DB-level enum check; cheaper than CHECK + app validation alone.
        sa.CheckConstraint(
            "side IN ('buy', 'sell')", name="ck_trades_side"
        ),
    )
    op.create_index(
        "ix_trades_portfolio_executed",
        "trades",
        ["portfolio_id", "executed_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_trades_portfolio_executed", table_name="trades")
    op.drop_table("trades")
