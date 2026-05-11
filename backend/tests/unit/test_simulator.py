"""Sanity tests for the market simulator.

We can't assert specific values from a stochastic process, but we can
check invariants: every tick has the right shape, prices stay positive,
spreads are non-negative, all configured symbols actually appear.
"""
from __future__ import annotations

import asyncio

import pytest

from app.core.constants import TICKERS
from app.ingestion.simulator import MarketSimulator, TICK_INTERVAL_SECONDS


@pytest.fixture
def sim() -> MarketSimulator:
    return MarketSimulator(seed=12345)


def test_initialises_state_for_every_ticker(sim: MarketSimulator) -> None:
    assert set(sim._state.keys()) == set(TICKERS)
    for sym in TICKERS:
        assert sim._state[sym]["price"] > 0


def test_step_invariants(sim: MarketSimulator) -> None:
    tick = sim._step("AAPL")
    assert tick.symbol == "AAPL"
    assert tick.close > 0
    assert tick.bid <= tick.close <= tick.ask  # mid-bracketed
    assert tick.ask - tick.bid >= 0  # non-negative spread
    assert tick.volume >= 1
    assert tick.ts > 0
    assert tick.server_ts > 0


def test_step_produces_movement(sim: MarketSimulator) -> None:
    # 100 steps should produce at least some change vs starting price.
    start = sim._state["AAPL"]["price"]
    last = start
    for _ in range(100):
        last = sim._step("AAPL").close
    # Movement should be small (per-tick σ ≈ 0.001) but non-zero.
    assert last != start


def test_spread_is_at_least_one_cent(sim: MarketSimulator) -> None:
    # Spread is max($0.01, 5bps × price); for $100+ stocks 5bps > 0.01.
    tick = sim._step("AAPL")
    assert tick.ask - tick.bid >= 0.01


async def test_stream_yields_all_symbols(sim: MarketSimulator) -> None:
    """Streaming should hit every symbol within a few cycles."""
    seen: set[str] = set()
    cycles = 0
    async for tick in sim.stream():
        seen.add(tick.symbol)
        if seen == set(TICKERS):
            break
        cycles += 1
        if cycles > len(TICKERS) * 3:
            pytest.fail(f"never saw all symbols; got {seen}")
    assert seen == set(TICKERS)


def test_tick_interval_is_short_enough_for_demo() -> None:
    # Sanity bound — the spec wants visible motion. If someone bumps this
    # above 1s the demo will feel laggy.
    assert TICK_INTERVAL_SECONDS <= 1.0
