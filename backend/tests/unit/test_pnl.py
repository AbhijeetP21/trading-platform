"""Unit tests for portfolio P&L computations."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from app.db.models import Position
from app.services.portfolio_service import compute_position_pnl


def _pos(symbol: str = "AAPL", qty: str = "10", avg: str = "100") -> Position:
    now = datetime.now(timezone.utc)
    return Position(
        portfolio_id=1,
        symbol=symbol,
        quantity=Decimal(qty),
        avg_cost=Decimal(avg),
        created_at=now,
        updated_at=now,
    )


def test_pnl_missing_price_returns_nulls():
    p = compute_position_pnl(_pos(), price=None)
    assert p.market_value is None
    assert p.unrealized_pnl is None
    assert p.unrealized_pnl_pct is None
    # Static fields still populated.
    assert p.symbol == "AAPL"
    assert p.quantity == 10.0
    assert p.avg_cost == 100.0


def test_pnl_at_cost_is_zero():
    p = compute_position_pnl(_pos(qty="10", avg="100"), price=100.0)
    assert p.market_value == 1000.0
    assert p.unrealized_pnl == 0.0
    assert p.unrealized_pnl_pct == 0.0


def test_pnl_gain_10pct():
    p = compute_position_pnl(_pos(qty="10", avg="100"), price=110.0)
    assert p.market_value == 1100.0
    assert p.unrealized_pnl == 100.0
    assert p.unrealized_pnl_pct == 10.0


def test_pnl_loss_20pct():
    p = compute_position_pnl(_pos(qty="10", avg="100"), price=80.0)
    assert p.market_value == 800.0
    assert p.unrealized_pnl == -200.0
    assert p.unrealized_pnl_pct == -20.0


def test_pnl_fractional_shares():
    p = compute_position_pnl(_pos(qty="0.5", avg="200"), price=300.0)
    assert p.market_value == 150.0
    assert p.unrealized_pnl == 50.0
    assert p.unrealized_pnl_pct == 50.0


def test_pnl_large_position():
    p = compute_position_pnl(_pos(qty="1000", avg="50"), price=75.0)
    assert p.market_value == 75_000.0
    assert p.unrealized_pnl == 25_000.0
    assert p.unrealized_pnl_pct == 50.0
