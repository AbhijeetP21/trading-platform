"""Risk metrics: VaR, Sharpe, Max Drawdown, Beta.

The four pure-math functions are at the top of the file — they take
numpy arrays and have no I/O. They're the most-reviewed code in any
fintech interview, so the implementations are deliberately textbook:
historical-simulation VaR, annualized Sharpe with the daily-compounded
risk-free rate, peak-to-trough max drawdown, and covariance-over-
variance beta.

`compute_risk()` is the orchestrator: it fetches daily closes from
the ticks hypertable via `time_bucket('1 day', ...)`, weights returns
by current market value, and packages the result into `RiskMetrics`.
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


# ---------------------------------------------------------------------
# Pure-math functions — unit-tested in tests/unit/test_risk_metrics.py
# ---------------------------------------------------------------------

def var_historical(
    returns: np.ndarray, confidence: float, portfolio_value: float
) -> float:
    """Historical-simulation Value-at-Risk in dollars.

    Returns a positive number: the loss at the given confidence level.
    E.g. var_95 = 1_000 means there is a 5% chance of losing at least
    $1,000 in one day.
    """
    if len(returns) < 2:
        return float("nan")
    percentile = (1.0 - confidence) * 100.0
    var_return = float(np.percentile(returns, percentile))
    # Negate so a typical (negative) left-tail return becomes a positive
    # dollar loss; convention matches Basel reports.
    return -var_return * portfolio_value


def sharpe_ratio(
    returns: np.ndarray, rf_annual: float, periods_per_year: int = 252
) -> float:
    """Annualized Sharpe ratio with daily-compounded risk-free rate."""
    if len(returns) < 2:
        return float("nan")
    rf_daily = (1.0 + rf_annual) ** (1.0 / periods_per_year) - 1.0
    excess = returns - rf_daily
    sigma = float(excess.std(ddof=1))
    if sigma == 0:
        return float("nan")
    return float(excess.mean() / sigma * math.sqrt(periods_per_year))


def max_drawdown(prices: np.ndarray) -> float:
    """Maximum peak-to-trough drawdown, as a positive fraction.

    0.25 means a 25% peak-to-trough decline.
    """
    if len(prices) < 2:
        return float("nan")
    running_peak = np.maximum.accumulate(prices)
    drawdowns = (running_peak - prices) / running_peak
    return float(drawdowns.max())


def beta(returns: np.ndarray, benchmark: np.ndarray) -> float:
    """Portfolio beta: cov(returns, benchmark) / var(benchmark)."""
    if len(returns) < 2 or len(benchmark) < 2:
        return float("nan")
    if len(returns) != len(benchmark):
        n = min(len(returns), len(benchmark))
        returns = returns[-n:]
        benchmark = benchmark[-n:]
    bench_var = float(benchmark.var(ddof=1))
    if bench_var == 0:
        return float("nan")
    cov = float(np.cov(returns, benchmark, ddof=1)[0][1])
    return cov / bench_var


# ---------------------------------------------------------------------
# Orchestrator — fetches data and runs the math above.
# ---------------------------------------------------------------------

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


async def compute_risk(
    session: AsyncSession,
    redis: Redis,
    portfolio_id: int,
    lookback_days: int | None = None,
) -> RiskMetrics | None:
    """Compute all four metrics. Returns None when the portfolio
    doesn't exist; returns RiskMetrics with NULL fields when there's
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

    # Weighted portfolio daily returns.
    port_returns = sum(
        returns_df[sym] * w
        for sym, w in weights.items()
        if sym in returns_df.columns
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


def _clean(x: float) -> float | None:
    """NaN/inf → None for clean JSON serialization."""
    if x is None or math.isnan(x) or math.isinf(x):
        return None
    return float(x)
