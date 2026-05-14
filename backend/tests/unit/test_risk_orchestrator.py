"""Tests for the (private) orchestrator helpers in risk_service.

These complement test_risk_metrics.py which covers the four pure-math
functions. Here we exercise the glue: portfolio weights from positions
and prices, NaN/inf scrubbing, and the "insufficient history" empty
shape.
"""
from __future__ import annotations

import math
from datetime import datetime, timezone
from decimal import Decimal

import pandas as pd

from app.db.models import Position
from app.services.risk_service import _clean, _empty, _weights


def _pos(symbol: str, qty: float, avg: float = 100.0) -> Position:
    now = datetime.now(timezone.utc)
    return Position(
        portfolio_id=1,
        symbol=symbol,
        quantity=Decimal(str(qty)),
        avg_cost=Decimal(str(avg)),
        created_at=now,
        updated_at=now,
    )


# -- _weights ----------------------------------------------------------

def test_weights_sum_to_one():
    positions = [_pos("AAPL", 10), _pos("MSFT", 5)]
    prices = pd.Series({"AAPL": 100.0, "MSFT": 200.0})
    w = _weights(positions, prices)
    assert math.isclose(sum(w.values()), 1.0, rel_tol=1e-9)


def test_weights_proportional_to_market_value():
    # AAPL 10 × $100 = $1000;  MSFT 5 × $200 = $1000 → 50/50.
    positions = [_pos("AAPL", 10), _pos("MSFT", 5)]
    prices = pd.Series({"AAPL": 100.0, "MSFT": 200.0})
    w = _weights(positions, prices)
    assert math.isclose(w["AAPL"], 0.5, rel_tol=1e-9)
    assert math.isclose(w["MSFT"], 0.5, rel_tol=1e-9)


def test_weights_concentrated_when_one_position_dominates():
    positions = [_pos("AAPL", 100), _pos("MSFT", 1)]
    prices = pd.Series({"AAPL": 100.0, "MSFT": 100.0})
    w = _weights(positions, prices)
    assert w["AAPL"] > 0.98
    assert w["MSFT"] < 0.02


def test_weights_empty_when_total_value_zero():
    positions = [_pos("AAPL", 10)]
    prices = pd.Series({"AAPL": 0.0})  # crashed-to-zero price
    assert _weights(positions, prices) == {}


def test_weights_skip_symbols_with_zero_value():
    # XYZ has no quote in `prices` → defaults to 0.0 → excluded.
    positions = [_pos("AAPL", 10), _pos("XYZ", 5)]
    prices = pd.Series({"AAPL": 100.0})
    w = _weights(positions, prices)
    assert "XYZ" not in w
    assert math.isclose(w["AAPL"], 1.0, rel_tol=1e-9)


def test_weights_handles_fractional_shares():
    positions = [_pos("AAPL", 0.5), _pos("MSFT", 0.25)]
    prices = pd.Series({"AAPL": 200.0, "MSFT": 400.0})
    # AAPL: 0.5 × 200 = 100;  MSFT: 0.25 × 400 = 100 → 50/50.
    w = _weights(positions, prices)
    assert math.isclose(w["AAPL"], 0.5, rel_tol=1e-9)
    assert math.isclose(w["MSFT"], 0.5, rel_tol=1e-9)


# -- _clean -----------------------------------------------------------

def test_clean_nan_returns_none():
    assert _clean(float("nan")) is None


def test_clean_positive_infinity_returns_none():
    assert _clean(float("inf")) is None


def test_clean_negative_infinity_returns_none():
    assert _clean(float("-inf")) is None


def test_clean_zero_passes_through():
    assert _clean(0.0) == 0.0


def test_clean_normal_float_passes_through():
    assert _clean(1.5) == 1.5
    assert _clean(-1.5) == -1.5
    assert _clean(1e-9) == 1e-9


def test_clean_none_returns_none():
    # Defensive: even though signature says float, None must not blow up.
    assert _clean(None) is None  # type: ignore[arg-type]


# -- _empty ----------------------------------------------------------

def test_empty_metrics_has_all_nulls():
    now = datetime.now(timezone.utc)
    m = _empty(portfolio_id=42, lookback=30, now=now)
    assert m.portfolio_id == 42
    assert m.var_95 is None
    assert m.var_99 is None
    assert m.sharpe is None
    assert m.max_drawdown is None
    assert m.beta is None
    assert m.lookback_days == 30
    assert m.calculated_at == now


def test_empty_metrics_lookback_propagates():
    now = datetime.now(timezone.utc)
    m = _empty(portfolio_id=1, lookback=7, now=now)
    assert m.lookback_days == 7
