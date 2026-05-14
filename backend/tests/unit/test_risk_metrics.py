"""Unit tests for the four pure risk-math functions.

Imports directly from :mod:`app.services.risk_metrics` (the post-split
location). The same names are re-exported from
:mod:`app.services.risk_service` for backward compatibility.
"""
from __future__ import annotations

import math

import numpy as np

from app.services.risk_metrics import (
    beta,
    max_drawdown,
    sharpe_ratio,
    var_historical,
)


class TestVaR:
    def test_var_is_positive(self, returns_normal):
        # Convention: positive number = expected loss at confidence.
        assert var_historical(returns_normal, 0.95, 100_000.0) > 0

    def test_var_99_strictly_worse_than_var_95(self, returns_normal):
        v95 = var_historical(returns_normal, 0.95, 100_000.0)
        v99 = var_historical(returns_normal, 0.99, 100_000.0)
        assert v99 > v95  # tail risk increases at higher confidence

    def test_var_scales_linearly_with_portfolio_value(self, returns_normal):
        v_1k = var_historical(returns_normal, 0.95, 1_000.0)
        v_10k = var_historical(returns_normal, 0.95, 10_000.0)
        assert math.isclose(v_10k, v_1k * 10.0, rel_tol=1e-9)

    def test_var_insufficient_history_is_nan(self):
        assert math.isnan(var_historical(np.array([0.01]), 0.95, 1000.0))


class TestSharpe:
    def test_sharpe_flat_returns_is_nan(self, returns_flat):
        # std=0 → undefined Sharpe.
        assert math.isnan(sharpe_ratio(returns_flat, 0.0))

    def test_sharpe_positive_drift_is_positive(self, returns_normal):
        # μ ≈ 0.001/day ≈ 25%/yr, σ ≈ 24%/yr → Sharpe in (0.5, 2.0).
        s = sharpe_ratio(returns_normal, 0.0)
        assert 0.5 < s < 2.0

    def test_higher_rf_lowers_sharpe(self, returns_normal):
        assert sharpe_ratio(returns_normal, 0.20) < sharpe_ratio(returns_normal, 0.0)

    def test_sharpe_too_few_returns_is_nan(self):
        assert math.isnan(sharpe_ratio(np.array([0.01]), 0.0))


class TestMaxDrawdown:
    def test_monotonic_increase_has_zero_drawdown(self, prices_uptrend):
        assert max_drawdown(prices_uptrend) == 0.0

    def test_known_25pct_drawdown(self, prices_with_drawdown):
        assert math.isclose(
            max_drawdown(prices_with_drawdown), 0.25, rel_tol=0.01
        )

    def test_drawdown_insufficient_history_is_nan(self):
        assert math.isnan(max_drawdown(np.array([100.0])))


class TestBeta:
    def test_beta_against_self_is_one(self, returns_normal):
        assert math.isclose(beta(returns_normal, returns_normal), 1.0, rel_tol=1e-9)

    def test_independent_series_have_near_zero_beta(self):
        rng = np.random.default_rng(42)
        r1 = rng.normal(0, 0.01, 1000)
        r2 = rng.normal(0, 0.01, 1000)
        assert abs(beta(r1, r2)) < 0.1

    def test_double_amplitude_has_beta_two(self):
        rng = np.random.default_rng(42)
        bench = rng.normal(0, 0.01, 500)
        port = 2.0 * bench
        assert math.isclose(beta(port, bench), 2.0, rel_tol=1e-6)

    def test_zero_variance_benchmark_is_nan(self):
        rng = np.random.default_rng(42)
        r = rng.normal(0, 0.01, 100)
        assert math.isnan(beta(r, np.zeros(100)))

    def test_mismatched_lengths_trims_to_min(self):
        rng = np.random.default_rng(42)
        bench = rng.normal(0, 0.01, 500)
        port = 2.0 * bench
        # Trim explicitly; result should still be ~2 because the trailing
        # window of both is correlated.
        assert math.isclose(beta(port[100:], bench), 2.0, rel_tol=1e-6)
