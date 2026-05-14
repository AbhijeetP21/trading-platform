"""Pure-math risk functions: VaR, Sharpe, Max Drawdown, Beta.

No I/O, no SQL, no settings dependency — every input is a numpy array
and every output is a float. Kept separate from the orchestrator
(`risk_service.compute_risk`) so they remain trivially unit-testable
and reusable from other services without dragging in the database
session or Pydantic Settings.

Implementations are deliberately textbook:
  * VaR        — historical-simulation, Basel-style positive-loss
  * Sharpe     — annualised, daily-compounded risk-free conversion
  * Max DD     — running peak / drawdown / max
  * Beta       — cov(port, bench) / var(bench)

The most-reviewed code in any fintech interview lives here.
"""
from __future__ import annotations

import math

import numpy as np


def var_historical(
    returns: np.ndarray, confidence: float, portfolio_value: float
) -> float:
    """Historical-simulation Value-at-Risk in dollars.

    Returns a positive number: the loss at the given confidence level.
    E.g. ``var_historical(returns, 0.95, 100_000) == 1_000`` means there
    is a 5% chance of losing at least $1,000 in one day.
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
    """Annualised Sharpe ratio with a daily-compounded risk-free rate."""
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

    ``0.25`` means a 25% peak-to-trough decline. Operates on a
    *price* (or cumulative-wealth) series, not returns.
    """
    if len(prices) < 2:
        return float("nan")
    running_peak = np.maximum.accumulate(prices)
    drawdowns = (running_peak - prices) / running_peak
    return float(drawdowns.max())


def beta(returns: np.ndarray, benchmark: np.ndarray) -> float:
    """Portfolio beta: cov(returns, benchmark) / var(benchmark).

    If the two arrays differ in length, both are trimmed to the
    *trailing* min length — matches the natural "align by recency"
    convention for returns series.
    """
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
