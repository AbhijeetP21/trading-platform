"""Risk orchestrator — fetches daily closes, calls the pure-math
functions in ``risk_metrics``, packages the result into ``RiskMetrics``.

The pure functions live in :mod:`app.services.risk_metrics` so the
math stays trivially testable. They are re-exported here for backward
compatibility (older imports of ``from app.services.risk_service
import beta`` keep working).
"""
from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.constants import BENCHMARK
from app.db.models import Position
from app.repositories import portfolio_repo
from app.schemas.risk import RiskMetrics
from app.services.risk_metrics import (
    beta,
    max_drawdown,
    sharpe_ratio,
    var_historical,
)

__all__ = [
    "compute_risk",
    # Re-exported for backward compatibility; new code should import
    # these from app.services.risk_metrics directly.
    "beta",
    "max_drawdown",
    "sharpe_ratio",
    "var_historical",
]


# --- SQL --------------------------------------------------------------

# TimescaleDB's first()/last() aggregates rather than a window subquery
# — they're built precisely for "the OHLC of a bar" and produce a
# single index-only group scan.
_DAILY_CLOSE_SQL = text(
    """
    SELECT
        time_bucket(INTERVAL '1 day', ts) AS day,
        last(close, ts) AS close
    FROM ticks
    WHERE symbol = :symbol
      AND ts >= :start
      AND ts <  :end
    GROUP BY day
    ORDER BY day ASC
    """
)


async def _fetch_daily_closes(
    session: AsyncSession, symbol: str, start: datetime, end: datetime
) -> pd.Series:
    res = await session.execute(
        _DAILY_CLOSE_SQL, {"symbol": symbol, "start": start, "end": end}
    )
    rows = res.all()
    if not rows:
        return pd.Series(dtype=float, name=symbol)
    return pd.Series(
        {row.day: float(row.close) for row in rows}, name=symbol
    ).sort_index()


# --- Orchestrator -----------------------------------------------------

async def compute_risk(
    session: AsyncSession,
    redis: Redis,
    portfolio_id: int,
    lookback_days: int | None = None,
) -> RiskMetrics | None:
    """Compute all four metrics. Returns None when the portfolio doesn't
    exist; returns ``RiskMetrics`` with NULL fields when there's
    insufficient history."""
    lookback = lookback_days or settings.RISK_LOOKBACK_DAYS

    portfolio = await portfolio_repo.get_portfolio(session, portfolio_id)
    if portfolio is None:
        return None
    positions = await portfolio_repo.get_positions(session, portfolio_id)

    now = datetime.now(timezone.utc)
    start = now - timedelta(days=lookback)

    if not positions:
        return _empty(portfolio_id, lookback, now)

    # Include the benchmark even if the portfolio doesn't hold it —
    # beta needs SPY returns over the same window.
    symbols = sorted({p.symbol for p in positions} | {BENCHMARK})
    series = {
        sym: await _fetch_daily_closes(session, sym, start, now)
        for sym in symbols
    }
    if any(s.empty for s in series.values()):
        return _empty(portfolio_id, lookback, now)

    # Join to common dates (intersect); drop NaN rows.
    df = pd.concat(series, axis=1).dropna()
    if len(df) < 2:
        return _empty(portfolio_id, lookback, now)

    returns_df = df.pct_change().dropna()
    if returns_df.empty:
        return _empty(portfolio_id, lookback, now)

    latest_prices = df.iloc[-1]
    weights = _weights(positions, latest_prices)
    if not weights:
        return _empty(portfolio_id, lookback, now)

    # Weighted portfolio daily returns. Generator + builtin sum() returns
    # int(0) on empty — guard with a default DataFrame column.
    matching = [sym for sym in weights if sym in returns_df.columns]
    if not matching:
        return _empty(portfolio_id, lookback, now)
    port_returns = sum(
        (returns_df[sym] * weights[sym] for sym in matching),
        start=pd.Series(0.0, index=returns_df.index),
    )
    port_returns_arr = port_returns.to_numpy(dtype=float)

    # Current portfolio dollar value — base for VaR scaling.
    pv = sum(
        float(p.quantity) * float(latest_prices.get(p.symbol, 0.0))
        for p in positions
    )

    # Cumulative wealth curve for max-drawdown.
    cum = (1.0 + port_returns).cumprod().to_numpy(dtype=float)

    bench_arr = (
        returns_df[BENCHMARK].to_numpy(dtype=float)
        if BENCHMARK in returns_df.columns
        else np.array([])
    )

    return RiskMetrics(
        portfolio_id=portfolio_id,
        var_95=_clean(var_historical(port_returns_arr, 0.95, pv)),
        var_99=_clean(var_historical(port_returns_arr, 0.99, pv)),
        sharpe=_clean(sharpe_ratio(port_returns_arr, settings.RF_RATE)),
        max_drawdown=_clean(max_drawdown(cum)),
        beta=_clean(beta(port_returns_arr, bench_arr)),
        calculated_at=now,
        lookback_days=lookback,
    )


# --- Helpers ----------------------------------------------------------

def _weights(
    positions: list[Position], latest_prices: pd.Series
) -> dict[str, float]:
    mv = {
        p.symbol: float(p.quantity) * float(latest_prices.get(p.symbol, 0.0))
        for p in positions
    }
    total = sum(mv.values())
    if total == 0:
        return {}
    return {sym: v / total for sym, v in mv.items() if v > 0}


def _empty(portfolio_id: int, lookback: int, now: datetime) -> RiskMetrics:
    return RiskMetrics(
        portfolio_id=portfolio_id,
        var_95=None, var_99=None, sharpe=None, max_drawdown=None, beta=None,
        calculated_at=now, lookback_days=lookback,
    )


def _clean(x: float | None) -> float | None:
    """NaN/inf → None for clean JSON serialisation."""
    if x is None or math.isnan(x) or math.isinf(x):
        return None
    return float(x)
