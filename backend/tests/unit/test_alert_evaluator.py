"""Tests for the four alert condition evaluators."""
from __future__ import annotations

from app.services.alert_service import (
    evaluate_percent_change,
    evaluate_price_above,
    evaluate_price_below,
    evaluate_volume_spike,
)


class TestPriceAbove:
    def test_triggers_at_threshold(self):
        assert evaluate_price_above(100.0, 100.0)

    def test_triggers_above_threshold(self):
        assert evaluate_price_above(100.0, 100.5)

    def test_does_not_trigger_below(self):
        assert not evaluate_price_above(100.0, 99.99)


class TestPriceBelow:
    def test_triggers_at_threshold(self):
        assert evaluate_price_below(100.0, 100.0)

    def test_triggers_below(self):
        assert evaluate_price_below(100.0, 99.5)

    def test_does_not_trigger_above(self):
        assert not evaluate_price_below(100.0, 100.01)


class TestPercentChange:
    def test_zero_change_does_not_trigger(self):
        assert not evaluate_percent_change(5.0, 100.0, 100.0)

    def test_5pct_up_triggers_5pct_threshold(self):
        assert evaluate_percent_change(5.0, 100.0, 105.0)

    def test_5pct_down_triggers_5pct_threshold(self):
        # Symmetric: |Δ| compares to threshold.
        assert evaluate_percent_change(5.0, 100.0, 95.0)

    def test_4pct_does_not_trigger_5pct(self):
        assert not evaluate_percent_change(5.0, 100.0, 104.0)

    def test_zero_old_price_does_not_trigger(self):
        assert not evaluate_percent_change(5.0, 0.0, 100.0)

    def test_negative_old_price_does_not_trigger(self):
        # Defensive — shouldn't happen but guard anyway.
        assert not evaluate_percent_change(5.0, -1.0, 100.0)


class TestVolumeSpike:
    def test_2x_baseline_triggers_at_2x(self):
        assert evaluate_volume_spike(2.0, 1000.0, 2000.0)

    def test_above_2x_triggers(self):
        assert evaluate_volume_spike(2.0, 1000.0, 5000.0)

    def test_below_threshold_does_not_trigger(self):
        assert not evaluate_volume_spike(2.0, 1000.0, 1999.0)

    def test_zero_baseline_does_not_trigger(self):
        assert not evaluate_volume_spike(2.0, 0.0, 1000.0)
