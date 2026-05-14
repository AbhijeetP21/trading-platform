"""Tests for the WebSocket connection limiter."""
from __future__ import annotations

import pytest

from app.api.ws import limiter


@pytest.fixture(autouse=True)
def _reset_limiter():
    # The limiter is module-level state; reset before every test to keep
    # the suite order-independent.
    limiter._count = 0
    yield
    limiter._count = 0


def test_acquires_a_slot():
    assert limiter.acquire() is True
    assert limiter.active_count() == 1


def test_release_decrements():
    limiter.acquire()
    limiter.release()
    assert limiter.active_count() == 0


def test_rejects_when_at_capacity():
    cap = limiter.capacity()
    for _ in range(cap):
        assert limiter.acquire() is True
    # cap+1th acquire fails.
    assert limiter.acquire() is False
    assert limiter.active_count() == cap


def test_capacity_reclaimed_after_release():
    cap = limiter.capacity()
    for _ in range(cap):
        limiter.acquire()
    assert limiter.acquire() is False  # saturated
    limiter.release()
    assert limiter.acquire() is True   # one slot freed
    assert limiter.active_count() == cap


def test_release_floors_at_zero():
    # Defensive: extra releases must not produce a negative count.
    limiter.release()
    limiter.release()
    assert limiter.active_count() == 0


def test_acquire_release_balanced_under_churn():
    # 10 cycles of acquire/release should net to zero held slots.
    for _ in range(10):
        assert limiter.acquire()
        limiter.release()
    assert limiter.active_count() == 0


def test_capacity_is_positive():
    assert limiter.capacity() > 0
