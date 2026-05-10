"""Tick repository — bulk inserts and OHLCV resampling reads."""
from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.ingestion.base import Tick
from app.schemas.tick import OHLCVBar


_INSERT_SQL = text(
    """
    INSERT INTO ticks (symbol, ts, open, high, low, close, volume, vwap)
    VALUES (:symbol, :ts, :open, :high, :low, :close, :volume, :vwap)
    """
)


# Use TimescaleDB's first()/last() aggregates rather than a window
# subquery — they're built precisely for this case (the OHLC of a bar)
# and produce a single index-only group scan.
_OHLCV_SQL = text(
    """
    SELECT
        time_bucket(CAST(:bucket AS INTERVAL), ts) AS bucket_ts,
        first(close, ts)  AS open,
        max(close)        AS high,
        min(close)        AS low,
        last(close, ts)   AS close,
        sum(volume)       AS volume,
        CASE
            WHEN COALESCE(sum(volume), 0) = 0 THEN avg(close)
            ELSE sum(close * volume)::NUMERIC / sum(volume)
        END               AS vwap
    FROM ticks
    WHERE symbol = :symbol
      AND ts >= :start
      AND ts <  :end
    GROUP BY bucket_ts
    ORDER BY bucket_ts ASC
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


async def fetch_ohlcv(
    session: AsyncSession,
    symbol: str,
    bucket: str,
    start: datetime,
    end: datetime,
) -> list[OHLCVBar]:
    """Resample raw ticks into OHLCV bars over [start, end)."""
    result = await session.execute(
        _OHLCV_SQL,
        {"symbol": symbol, "bucket": bucket, "start": start, "end": end},
    )
    return [
        OHLCVBar(
            ts=row.bucket_ts.timestamp(),
            open=float(row.open),
            high=float(row.high),
            low=float(row.low),
            close=float(row.close),
            volume=int(row.volume or 0),
            vwap=float(row.vwap if row.vwap is not None else row.close),
        )
        for row in result.all()
    ]
