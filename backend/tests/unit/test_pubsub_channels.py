"""Tests for pub/sub channel naming.

Channel names are referenced from publishers and subscribers across
multiple files; any drift here splits the bus silently. These
tests lock the format in place.
"""
from __future__ import annotations

from app.pubsub import channels


def test_tick_channel_format():
    assert channels.tick_channel("AAPL") == "tick:AAPL"


def test_orderbook_channel_format():
    assert channels.orderbook_channel("AAPL") == "ob:AAPL"


def test_quote_cache_key_format():
    assert channels.quote_cache_key("AAPL") == "quote:AAPL"


def test_alerts_channel_constant():
    assert channels.ALERTS_CHANNEL == "alerts:fired"


def test_tick_channel_differs_by_symbol():
    assert channels.tick_channel("AAPL") != channels.tick_channel("MSFT")


def test_tick_channel_disjoint_from_orderbook_channel():
    # Patterns: tick:*, ob:*, quote:* must not collide.
    assert channels.tick_channel("AAPL") != channels.orderbook_channel("AAPL")
    assert channels.tick_channel("AAPL") != channels.quote_cache_key("AAPL")
    assert channels.orderbook_channel("AAPL") != channels.quote_cache_key("AAPL")


def test_alerts_channel_disjoint_from_per_symbol_channels():
    # The evaluator psubscribes "tick:*"; alerts:fired must not match.
    assert not channels.ALERTS_CHANNEL.startswith("tick:")
    assert not channels.ALERTS_CHANNEL.startswith("ob:")
