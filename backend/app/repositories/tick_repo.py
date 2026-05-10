"""Tick repository — bulk inserts and time-bucket OHLCV reads.

The hot path is bulk insert (one batch per N ticks) — done via
`session.execute(insert_stmt, [params, ...])` which translates to a
single `executemany`. Reads are kept here even though they're SELECTs
to keep all SQL for one table colocated.
"""
from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.ingestion.base import Tick


_INSERT_SQL = text(
    """
    INSERT INTO ticks (symbol, ts, open, high, low, close, volume, vwap)
    VALUES (:symbol, :ts, :open, :high, :low, :close, :volume, :vwap)
    """
)


async def insert_ticks(session: AsyncSession, ticks: Iterable[Tick]) -> int:
    """Bulk insert via executemany. Returns rows inserted."""
    rows = [
        {
            "symbol": t.symbol,
            "ts": datetime.fromtimestamp(t.ts, tz=timezone.utc),
            # Decimal(str(...)) — going through str avoids the
            # float→Decimal precision-leak (Decimal(0.1) != Decimal('0.1')).
            "open": Decimal(str(t.open)),
            "high": Decimal(str(t.high)),
            "low": Decimal(str(t.low)),
            "close": Decimal(str(t.close)),
            "volume": int(t.volume),
            "vwap": Decimal(str(t.vwap)),
        }
        for t in ticks
    ]
    if not rows:
        return 0
    await session.execute(_INSERT_SQL, rows)
    await session.commit()
    return len(rows)
