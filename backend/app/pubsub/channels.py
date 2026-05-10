"""Centralized Redis channel + cache key naming.

Keeping channel names in one place avoids drift between publishers and
subscribers and makes refactors trivial.
"""
from __future__ import annotations


def tick_channel(symbol: str) -> str:
    return f"tick:{symbol}"


def orderbook_channel(symbol: str) -> str:
    return f"ob:{symbol}"


def quote_cache_key(symbol: str) -> str:
    """Latest-quote cache; TTL'd at the publisher."""
    return f"quote:{symbol}"


# Single global channel for triggered alerts; subscribers fan-out
# client-side.
ALERTS_CHANNEL = "alerts:fired"
