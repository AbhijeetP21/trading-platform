"""Market simulator — geometric Brownian motion per symbol.

Used when INGESTION_MODE != "alpaca". Per-symbol drift (μ) and
annualized vol (σ) live in `app.core.constants.SYMBOL_PROFILE` and are
calibrated against rough historical averages so SPY ≠ TSLA — important
for an interview demo where reviewers will eyeball the chart.

The DT_YEARS constant compresses trading time so movement is visible
within a demo session without distorting the relative volatilities.
At 4 ticks/s and DT_YEARS=1e-5, one trading "year" elapses every
~7 real hours.
"""
from __future__ import annotations

import asyncio
import math
import random
import time
from collections.abc import AsyncIterator

from app.core.constants import SYMBOL_PROFILE, TICKERS
from app.ingestion.base import IngestionClient, Tick

# Simulated trading-time per emitted tick (in years).
DT_YEARS = 1e-5

# Real-time pacing between tick batches; 250ms => 4 batches/sec.
TICK_INTERVAL_SECONDS = 0.25


class MarketSimulator(IngestionClient):
    def __init__(self, seed: int | None = None) -> None:
        self._rand = random.Random(seed)
        # Per-symbol state: only the running price is needed; OHLC bars
        # are produced by aggregating closes server-side.
        self._state: dict[str, dict[str, float]] = {
            sym: {
                "price": SYMBOL_PROFILE[sym]["price"],
                "drift": SYMBOL_PROFILE[sym]["drift"],
                "vol":   SYMBOL_PROFILE[sym]["vol"],
            }
            for sym in TICKERS
        }

    async def stream(self) -> AsyncIterator[Tick]:
        while True:
            await asyncio.sleep(TICK_INTERVAL_SECONDS)
            # All symbols tick on the same cadence. In real life the
            # tape order is interleaved; for a demo the ordering doesn't
            # affect aggregations and keeps the loop trivial.
            for sym in TICKERS:
                yield self._step(sym)

    def _step(self, sym: str) -> Tick:
        s = self._state[sym]
        # GBM increment: dS/S = μ dt + σ √dt Z, Z ~ N(0,1)
        z = self._rand.gauss(0.0, 1.0)
        ret = s["drift"] * DT_YEARS + s["vol"] * math.sqrt(DT_YEARS) * z
        # Clamp at $0.01 — a stock crashing to negative would break the
        # downstream NUMERIC(18,4) column and is unrealistic.
        new_price = max(0.01, s["price"] * (1.0 + ret))
        s["price"] = new_price

        # Per-tick volume: log-normal centered around ~1.8k shares with
        # wide tails so the volume histogram in the UI looks realistic.
        vol = max(1, int(self._rand.lognormvariate(7.5, 0.5)))

        # Spread: max($0.01, 5 bps of price). Real spreads are tighter
        # for liquid names but 5 bps reads naturally in the UI.
        spread = max(0.01, 0.0005 * new_price)
        bid = new_price - spread / 2
        ask = new_price + spread / 2

        return Tick(
            symbol=sym,
            ts=time.time(),
            # Each emitted "tick" is itself a 1-tick bar; meaningful OHLC
            # bars are produced by the OHLCV resampling endpoint via
            # TimescaleDB time_bucket().
            open=round(new_price, 4),
            high=round(new_price, 4),
            low=round(new_price, 4),
            close=round(new_price, 4),
            volume=vol,
            # Per-tick "VWAP" == close; the resampling endpoint computes
            # the real volume-weighted average over each bar.
            vwap=round(new_price, 4),
            bid=round(bid, 4),
            ask=round(ask, 4),
        )
