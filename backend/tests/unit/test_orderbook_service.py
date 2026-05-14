"""Tests for the in-memory order-book simulator.

Covers the invariants that the depth-bar UI relies on:
  - exactly 5 levels per side
  - bids descending, asks ascending
  - levels bracket the mid
  - sizes grow with depth (on average — there's jitter)
  - state is keyed by symbol and replaced on each tick
"""
from __future__ import annotations

import time

import pytest

from app.ingestion.base import Tick
from app.services.orderbook_service import (
    _books,
    get_book,
    update_from_tick,
)


@pytest.fixture(autouse=True)
def _reset_book_state():
    """Clear module-level state between tests."""
    _books.clear()
    yield
    _books.clear()


def _tick(
    symbol: str = "AAPL",
    bid: float = 99.0,
    ask: float = 101.0,
    close: float | None = None,
) -> Tick:
    if close is None:
        close = (bid + ask) / 2
    return Tick(
        symbol=symbol,
        ts=1000.0,
        open=close,
        high=close,
        low=close,
        close=close,
        volume=100,
        vwap=close,
        bid=bid,
        ask=ask,
        server_ts=1000.0,
    )


def test_book_has_five_levels_per_side():
    book = update_from_tick(_tick())
    assert len(book.bids) == 5
    assert len(book.asks) == 5


def test_bids_sorted_descending():
    book = update_from_tick(_tick())
    prices = [lvl.price for lvl in book.bids]
    assert prices == sorted(prices, reverse=True)


def test_asks_sorted_ascending():
    book = update_from_tick(_tick())
    prices = [lvl.price for lvl in book.asks]
    assert prices == sorted(prices)


def test_best_bid_below_best_ask():
    book = update_from_tick(_tick(bid=99.0, ask=101.0))
    assert book.bids[0].price < book.asks[0].price


def test_levels_bracket_the_mid():
    book = update_from_tick(_tick(bid=99.0, ask=101.0))
    mid = 100.0
    assert all(b.price < mid for b in book.bids)
    assert all(a.price > mid for a in book.asks)


def test_sizes_grow_with_depth_on_average():
    """Geometric growth (1.5^i) with ±30% jitter — deeper levels are
    larger in aggregate even though individual levels may vary."""
    book = update_from_tick(_tick())
    shallow = sum(lvl.size for lvl in book.bids[:2])
    deep = sum(lvl.size for lvl in book.bids[-2:])
    assert deep > shallow


def test_all_sizes_positive():
    book = update_from_tick(_tick())
    for lvl in [*book.bids, *book.asks]:
        assert lvl.size >= 1


def test_cached_book_returned_by_get_book():
    update_from_tick(_tick("AAPL"))
    cached = get_book("AAPL")
    assert cached is not None
    assert cached.symbol == "AAPL"


def test_get_book_returns_none_when_not_seeded():
    assert get_book("NEVER") is None


def test_multiple_symbols_kept_separate():
    update_from_tick(_tick("AAPL", bid=99.0, ask=101.0))
    update_from_tick(_tick("MSFT", bid=400.0, ask=402.0))

    aapl = get_book("AAPL")
    msft = get_book("MSFT")

    assert aapl is not None and msft is not None
    assert aapl.bids[0].price < 100
    assert msft.bids[0].price > 399


def test_subsequent_update_replaces_book():
    update_from_tick(_tick("AAPL", bid=99.0, ask=101.0))
    update_from_tick(_tick("AAPL", bid=150.0, ask=152.0))

    book = get_book("AAPL")
    assert book is not None
    # Best bid moved up from ~99 to ~150.
    assert book.bids[0].price > 100


def test_server_ts_within_window_of_now():
    before = time.time()
    book = update_from_tick(_tick())
    after = time.time()
    assert before <= book.server_ts <= after


def test_minimum_spread_clamped_when_bid_equals_ask():
    """Degenerate tick with bid == ask still produces a usable book —
    the orderbook service clamps spread to $0.01 minimum."""
    book = update_from_tick(_tick(bid=100.0, ask=100.0))
    # Step i=0 is spread * 1; with clamp spread >= 0.01, first level
    # on each side is at least $0.01 off mid → $0.02 total spread.
    assert book.asks[0].price - book.bids[0].price >= 0.02


def test_spread_scales_with_price():
    """Geometric depth: 5 bps of mid, but level steps follow the
    tick's spread directly. With wider spread, deeper levels are
    further from mid."""
    narrow = update_from_tick(_tick("AAPL", bid=99.95, ask=100.05))
    wide = update_from_tick(_tick("AAPL", bid=99.0, ask=101.0))
    # Deepest bid on the wide book is further below mid than on
    # the narrow book.
    assert (100.0 - wide.bids[-1].price) > (100.0 - narrow.bids[-1].price)
