"""Seed script — loads a sample portfolio, 30 days of OHLCV history,
and 3 demo alerts. Idempotent: safe to re-run.

Run from inside the backend container (the docker-compose entrypoint
invokes it automatically on first boot), or on the host:

    cd backend
    python seed.py
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from decimal import Decimal

from loguru import logger
from sqlalchemy import text

from app.core.constants import TICKERS
from app.core.logging import configure_logging
from app.db.session import SessionLocal, engine
from app.repositories import alert_repo, portfolio_repo


SAMPLE_POSITIONS: list[tuple[str, str, str]] = [
    # (symbol, quantity, avg_cost)
    ("AAPL", "10", "180"),
    ("MSFT", "5",  "400"),
    ("NVDA", "8",  "750"),
    ("TSLA", "15", "230"),
    ("SPY",  "20", "520"),
]


async def _ensure_demo_portfolio() -> int:
    async with SessionLocal() as session:
        existing = await portfolio_repo.list_portfolios(session)
        match = next((p for p in existing if p.name == "Demo Portfolio"), None)
        if match is not None:
            logger.info("seed: portfolio exists | id={i}", i=match.id)
            return match.id

        portfolio = await portfolio_repo.create_portfolio(
            session,
            name="Demo Portfolio",
            description="Pre-loaded by seed.py for demos.",
        )
        for symbol, qty, avg in SAMPLE_POSITIONS:
            await portfolio_repo.create_position(
                session, portfolio.id, symbol, Decimal(qty), Decimal(avg)
            )
        logger.info(
            "seed: created portfolio | id={i} positions={n}",
            i=portfolio.id, n=len(SAMPLE_POSITIONS),
        )
        return portfolio.id


async def _load_historical_ohlcv() -> None:
    # Defer the yfinance import: it's a slow network-using library and
    # we'd rather not block module load when no history is needed.
    import yfinance as yf

    async with SessionLocal() as session:
        result = await session.execute(text("SELECT COUNT(*) FROM ticks"))
        count = int(result.scalar_one() or 0)
        if count > 100:
            logger.info(
                "seed: ticks table has {n} rows; skipping history load", n=count
            )
            return

        for symbol in TICKERS:
            try:
                # multi_level_index=False keeps columns flat
                # (Open/High/Low/Close/Volume) — newer yfinance returns
                # a MultiIndex by default which would break row["Open"].
                # asyncio.to_thread keeps the sync yf.download off the
                # event loop so the rest of the seed (and any logging)
                # stays responsive.
                bars = await asyncio.to_thread(
                    yf.download,
                    symbol,
                    period="30d",
                    interval="1d",
                    progress=False,
                    auto_adjust=True,
                    multi_level_index=False,
                )
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "seed: yfinance failed for {s} | {e!r}", s=symbol, e=exc
                )
                continue
            if bars is None or bars.empty:
                continue

            # yfinance returns the daily bar timestamped at market open
            # in the exchange's local tz. Normalize to UTC for storage.
            rows: list[dict] = []
            for ts_idx, row in bars.iterrows():
                ts_py = ts_idx.to_pydatetime()
                if ts_py.tzinfo is None:
                    ts_py = ts_py.replace(tzinfo=timezone.utc)
                else:
                    ts_py = ts_py.astimezone(timezone.utc)
                close = float(row["Close"])
                rows.append(
                    {
                        "symbol": symbol,
                        "ts": ts_py,
                        "open": Decimal(str(float(row["Open"]))),
                        "high": Decimal(str(float(row["High"]))),
                        "low":  Decimal(str(float(row["Low"]))),
                        "close": Decimal(str(close)),
                        "volume": int(row["Volume"]),
                        "vwap": Decimal(str(close)),
                    }
                )
            if rows:
                await session.execute(
                    text(
                        "INSERT INTO ticks "
                        "(symbol, ts, open, high, low, close, volume, vwap) "
                        "VALUES (:symbol, :ts, :open, :high, :low, :close, "
                        ":volume, :vwap)"
                    ),
                    rows,
                )
                logger.info(
                    "seed: loaded {n} bars | sym={s}", n=len(rows), s=symbol
                )
        await session.commit()


async def _ensure_demo_alerts() -> None:
    async with SessionLocal() as session:
        existing = await alert_repo.list_alerts(session)
        if existing:
            logger.info("seed: {n} alerts already exist; skipping", n=len(existing))
            return

        # 1. SPY breaks above 600 (price threshold).
        await alert_repo.create_alert(
            session,
            symbol="SPY", condition_type="price_above",
            threshold=Decimal("600"), window_seconds=None,
        )
        # 2. NVDA dips below 800 (price threshold).
        await alert_repo.create_alert(
            session,
            symbol="NVDA", condition_type="price_below",
            threshold=Decimal("800"), window_seconds=None,
        )
        # 3. TSLA moves >2% within a minute (percent_change).
        await alert_repo.create_alert(
            session,
            symbol="TSLA", condition_type="percent_change",
            threshold=Decimal("2"), window_seconds=60,
        )
        logger.info("seed: created 3 demo alerts")


async def main() -> None:
    configure_logging()
    logger.info("seed: starting | t={t}", t=datetime.now(timezone.utc).isoformat())
    await _ensure_demo_portfolio()
    await _load_historical_ohlcv()
    await _ensure_demo_alerts()
    await engine.dispose()
    logger.info("seed: done")


if __name__ == "__main__":
    asyncio.run(main())
