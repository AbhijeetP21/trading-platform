"""In-memory simulated order book.

The book is reactive: `update_from_tick` is called on every tick and
regenerates the 5-deep ladder around the new mid. This is a *simulated*
book — Alpaca's free feed doesn't include depth, so we build a
plausible-looking ladder from spread and a depth-decay function. When
real depth feeds are wired up later this module is the only one that
changes.
"""
from __future__ import annotations

import random
import time

from app.ingestion.base import Tick
from app.schemas.orderbook import OrderBook, OrderBookLevel


# Per-process state. Reads (REST + WS) and writes (worker) are all on
# the same event loop so no lock is needed.
_books: dict[str, OrderBook] = {}

# Seeded so repeated demos produce slightly different but stable shapes.
_rand = random.Random(42)

# Top-N depth shown in the UI.
_LEVELS = 5

# Geometric size growth per level — deeper liquidity at wider prices,
# matching how real books look.
_SIZE_GROWTH = 1.5
_BASE_SIZE = 100


def update_from_tick(tick: Tick) -> OrderBook:
    """Generate a fresh book around the tick's mid; cache and return it."""
    mid = (tick.bid + tick.ask) / 2
    spread = max(0.01, tick.ask - tick.bid)

    bids: list[OrderBookLevel] = []
    asks: list[OrderBookLevel] = []
    for i in range(_LEVELS):
        step = spread * (i + 1)
        # Jitter ±30% so the depth bars animate without looking fake.
        jitter = _rand.uniform(0.7, 1.3)
        size = max(1, int(_BASE_SIZE * (_SIZE_GROWTH ** i) * jitter))
        bids.append(OrderBookLevel(price=round(mid - step, 4), size=size))
        asks.append(OrderBookLevel(price=round(mid + step, 4), size=size))

    book = OrderBook(
        symbol=tick.symbol,
        bids=bids,
        asks=asks,
        server_ts=time.time(),
    )
    _books[tick.symbol] = book
    return book


def get_book(symbol: str) -> OrderBook | None:
    return _books.get(symbol)
