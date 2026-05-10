"""create ticks hypertable

Revision ID: 0001
Revises:
Create Date: 2026-05-10 00:00:00

"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op


revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # TimescaleDB ships as a Postgres extension; create it idempotently so
    # `alembic upgrade head` is safe to re-run on existing DBs.
    op.execute("CREATE EXTENSION IF NOT EXISTS timescaledb;")

    # NUMERIC(18,4) gives enough precision for any traded price while
    # keeping money out of float arithmetic. BIGINT volume covers a full
    # day's traded shares of even the most-active ETFs.
    op.execute(
        """
        CREATE TABLE ticks (
            symbol  TEXT        NOT NULL,
            ts      TIMESTAMPTZ NOT NULL,
            open    NUMERIC(18, 4),
            high    NUMERIC(18, 4),
            low     NUMERIC(18, 4),
            close   NUMERIC(18, 4) NOT NULL,
            volume  BIGINT,
            vwap    NUMERIC(18, 4)
        );
        """
    )

    # 1-day chunks: small enough that the 30-day risk lookback hits ~30
    # chunks (each cleanly indexed) and large enough that chunk-management
    # overhead stays negligible at our tick rate.
    op.execute(
        """
        SELECT create_hypertable(
            'ticks',
            'ts',
            chunk_time_interval => INTERVAL '1 day',
            if_not_exists       => TRUE
        );
        """
    )

    # (symbol ASC, ts DESC) supports the most common query shape:
    # "last N ticks for symbol X" — used by every WS handler and the
    # OHLCV endpoint. The hypertable already maintains a (ts) index.
    op.execute("CREATE INDEX ix_ticks_symbol_ts ON ticks (symbol, ts DESC);")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS ticks;")
    # Extension is left in place: dropping it would remove hypertable
    # metadata for any other table that uses it.
