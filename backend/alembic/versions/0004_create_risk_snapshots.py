"""create risk_snapshots

Revision ID: 0004
Revises: 0003
Create Date: 2026-05-10 00:00:03

"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0004"
down_revision: Union[str, None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # All metrics nullable: when a portfolio has fewer than
    # RISK_LOOKBACK_DAYS of history we want NULL, not a bogus 0 — the API
    # surfaces NULL as `null`, and the frontend renders it as "—".
    op.create_table(
        "risk_snapshots",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "portfolio_id",
            sa.Integer,
            sa.ForeignKey("portfolios.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("var_95", sa.Numeric(18, 4), nullable=True),
        sa.Column("var_99", sa.Numeric(18, 4), nullable=True),
        sa.Column("sharpe", sa.Numeric(18, 6), nullable=True),
        sa.Column("max_drawdown", sa.Numeric(18, 6), nullable=True),
        sa.Column("beta", sa.Numeric(18, 6), nullable=True),
        sa.Column(
            "calculated_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.text("NOW()"),
        ),
    )
    # Always queried as "most-recent N snapshots for portfolio X". DESC
    # on the time column gives us a single index scan for both the
    # /risk and /risk/history endpoints.
    op.execute(
        "CREATE INDEX ix_risk_snapshots_portfolio_calc "
        "ON risk_snapshots (portfolio_id, calculated_at DESC);"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_risk_snapshots_portfolio_calc;")
    op.drop_table("risk_snapshots")
