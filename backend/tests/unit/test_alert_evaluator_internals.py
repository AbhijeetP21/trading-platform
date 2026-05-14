"""Tests for the alert_evaluator helpers.

`test_alert_evaluator.py` covers the four pure-function evaluators
themselves (`evaluate_price_above` etc.). This file covers the worker
plumbing that feeds them:

- `_trim`               — time-based deque eviction
- `_price_at_or_before` — buffer lookup at a past timestamp
- `_volume_in_window`   — running-window volume sum
- `_evaluate_alert`     — dispatch from `condition_type` to the
                          right pure function with the right inputs
"""
from __future__ import annotations

from collections import deque
from datetime import datetime, timezone
from decimal import Decimal

import pytest

from app.db.models import Alert
from app.ingestion.base import Tick
from app.workers.alert_evaluator import (
    _BUFFER_SECONDS,
    _evaluate_alert,
    _price_at_or_before,
    _trim,
    _volume_in_window,
)


# -- helpers -----------------------------------------------------------

def _alert(
    condition_type: str,
    threshold: float,
    *,
    window_seconds: int | None = None,
    alert_id: int = 1,
) -> Alert:
    return Alert(
        id=alert_id,
        symbol="AAPL",
        condition_type=condition_type,
        threshold=Decimal(str(threshold)),
        window_seconds=window_seconds,
        is_active=True,
        triggered_at=None,
        created_at=datetime.now(timezone.utc),
    )


def _tick(close: float = 100.0, volume: int = 100, ts: float = 1_000.0) -> Tick:
    return Tick(
        symbol="AAPL",
        ts=ts,
        open=close,
        high=close,
        low=close,
        close=close,
        volume=volume,
        vwap=close,
        bid=close - 0.01,
        ask=close + 0.01,
        server_ts=ts,
    )


# -- _trim -------------------------------------------------------------

class TestTrim:
    def test_evicts_entries_older_than_buffer_window(self):
        # Anything with ts < (now - _BUFFER_SECONDS) is dropped.
        buf = deque([
            (0.0, 100.0, 10),
            (1.0, 101.0, 10),
            (5_000.0, 102.0, 10),  # within window when now=5_000
        ])
        _trim(buf, now=5_000.0)
        # _BUFFER_SECONDS == 3600, cutoff = 1400; first two evicted.
        assert list(buf) == [(5_000.0, 102.0, 10)]

    def test_noop_when_all_entries_fresh(self):
        buf = deque([(2_000.0, 100.0, 10), (2_500.0, 101.0, 10)])
        _trim(buf, now=2_500.0)
        assert len(buf) == 2

    def test_handles_empty_buffer(self):
        buf: deque = deque()
        _trim(buf, now=1_000.0)
        assert len(buf) == 0

    def test_buffer_window_constant_is_one_hour(self):
        # The longest configurable alert window_seconds is 3600
        # (enforced by AlertCreate validation). The buffer must cover it.
        assert _BUFFER_SECONDS >= 3_600


# -- _price_at_or_before ----------------------------------------------

class TestPriceAtOrBefore:
    def test_returns_exact_match(self):
        buf = deque([(100.0, 99.0, 10), (200.0, 100.0, 10), (300.0, 101.0, 10)])
        assert _price_at_or_before(buf, 200.0) == 100.0

    def test_returns_most_recent_strictly_before(self):
        buf = deque([(100.0, 99.0, 10), (200.0, 100.0, 10), (300.0, 101.0, 10)])
        assert _price_at_or_before(buf, 250.0) == 100.0

    def test_returns_none_when_all_entries_after_target(self):
        buf = deque([(100.0, 99.0, 10), (200.0, 100.0, 10)])
        assert _price_at_or_before(buf, 50.0) is None

    def test_returns_none_for_empty_buffer(self):
        assert _price_at_or_before(deque(), 100.0) is None

    def test_returns_latest_when_target_in_future(self):
        buf = deque([(100.0, 99.0, 10), (200.0, 100.0, 10)])
        assert _price_at_or_before(buf, 999.0) == 100.0


# -- _volume_in_window ------------------------------------------------

class TestVolumeInWindow:
    def test_sums_volumes_at_or_after_start(self):
        buf = deque([
            (100.0, 99.0, 10),
            (200.0, 100.0, 20),
            (300.0, 101.0, 30),
        ])
        # start_ts=200 → include the (200, ..., 20) and (300, ..., 30)
        assert _volume_in_window(buf, start_ts=200.0) == 50

    def test_returns_zero_for_empty_buffer(self):
        assert _volume_in_window(deque(), start_ts=100.0) == 0

    def test_returns_zero_when_all_entries_too_old(self):
        buf = deque([(100.0, 99.0, 10), (200.0, 100.0, 20)])
        assert _volume_in_window(buf, start_ts=999.0) == 0

    def test_sums_all_when_start_before_all_entries(self):
        buf = deque([(100.0, 99.0, 10), (200.0, 100.0, 20)])
        assert _volume_in_window(buf, start_ts=0.0) == 30


# -- _evaluate_alert ---------------------------------------------------

class TestEvaluatePriceAbove:
    async def test_fires_at_threshold(self):
        fired, px = await _evaluate_alert(
            _alert("price_above", 100), _tick(close=100), deque()
        )
        assert fired and px == 100.0

    async def test_fires_above_threshold(self):
        fired, _ = await _evaluate_alert(
            _alert("price_above", 100), _tick(close=105), deque()
        )
        assert fired

    async def test_does_not_fire_below_threshold(self):
        fired, _ = await _evaluate_alert(
            _alert("price_above", 100), _tick(close=99.99), deque()
        )
        assert not fired


class TestEvaluatePriceBelow:
    async def test_fires_at_threshold(self):
        fired, _ = await _evaluate_alert(
            _alert("price_below", 100), _tick(close=100), deque()
        )
        assert fired

    async def test_fires_below_threshold(self):
        fired, _ = await _evaluate_alert(
            _alert("price_below", 100), _tick(close=95), deque()
        )
        assert fired

    async def test_does_not_fire_above_threshold(self):
        fired, _ = await _evaluate_alert(
            _alert("price_below", 100), _tick(close=100.01), deque()
        )
        assert not fired


class TestEvaluatePercentChange:
    async def test_fires_when_change_exceeds_threshold(self):
        alert = _alert("percent_change", 5.0, window_seconds=60)
        # Baseline 100 sixty seconds ago; current price 106 → 6%.
        buf = deque([(940.0, 100.0, 10)])
        fired, _ = await _evaluate_alert(alert, _tick(close=106, ts=1_000), buf)
        assert fired

    async def test_does_not_fire_below_threshold(self):
        alert = _alert("percent_change", 5.0, window_seconds=60)
        buf = deque([(940.0, 100.0, 10)])
        fired, _ = await _evaluate_alert(alert, _tick(close=104, ts=1_000), buf)
        assert not fired

    async def test_fires_on_negative_change_too(self):
        # percent_change uses |Δ|, so a 6% drop also fires.
        alert = _alert("percent_change", 5.0, window_seconds=60)
        buf = deque([(940.0, 100.0, 10)])
        fired, _ = await _evaluate_alert(alert, _tick(close=94, ts=1_000), buf)
        assert fired

    async def test_does_not_fire_without_baseline(self):
        # Empty buffer: no historical price to compare against.
        alert = _alert("percent_change", 5.0, window_seconds=60)
        fired, _ = await _evaluate_alert(alert, _tick(close=200), deque())
        assert not fired

    async def test_default_window_when_missing(self):
        # window_seconds=None should default rather than crash. The
        # implementation falls back to 60s.
        alert = _alert("percent_change", 5.0, window_seconds=None)
        buf = deque([(940.0, 100.0, 10)])
        fired, _ = await _evaluate_alert(alert, _tick(close=106, ts=1_000), buf)
        assert fired


class TestEvaluateVolumeSpike:
    async def test_fires_when_recent_volume_exceeds_baseline_multiplier(self):
        # window 60s; recent volume in window must exceed baseline * threshold.
        # baseline = total_volume / slices; slices = _BUFFER_SECONDS // window.
        alert = _alert("volume_spike", 2.0, window_seconds=60)
        # Fill buf such that average per 60s slice is low (10/slice),
        # then current tick has a huge volume → exceeds 2× average.
        buf = deque([(ts, 100.0, 10) for ts in range(0, 1_000, 60)])
        # Recent volume in last 60s of 940→1000 from (940,..,10): 10.
        # Baseline = sum(all)/slices = 170 / 60 ≈ 2.83 → 2× = 5.66.
        # Recent volume 10 > 5.66 → fires.
        fired, _ = await _evaluate_alert(alert, _tick(volume=10, ts=1_000), buf)
        assert fired

    async def test_does_not_fire_when_volume_in_window_below_threshold(self):
        # Empty buffer → total=0, baseline=0 → guard returns False.
        alert = _alert("volume_spike", 2.0, window_seconds=60)
        fired, _ = await _evaluate_alert(alert, _tick(volume=10_000), deque())
        assert not fired


class TestEvaluateUnknownCondition:
    async def test_unknown_condition_returns_false(self):
        # Future-proofing: an alert with a condition_type the evaluator
        # doesn't recognise must not silently fire (or crash).
        alert = _alert("totally_made_up", 100)
        fired, _ = await _evaluate_alert(alert, _tick(close=999), deque())
        assert not fired


# pytest-asyncio in auto mode (configured in pytest.ini) discovers async
# `def test_*` automatically. The module-level marker below is a safety
# belt in case asyncio_mode is ever flipped to "strict".
pytestmark = pytest.mark.asyncio
