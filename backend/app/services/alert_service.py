"""Alert condition evaluators.

Pure functions, fully unit-testable. The worker layer
(`workers/alert_evaluator.py`) is responsible for fetching the
right inputs (current tick, rolling history window, baseline volume).
"""
from __future__ import annotations


def evaluate_price_above(threshold: float, current_price: float) -> bool:
    """Fire when current price ≥ threshold."""
    return current_price >= threshold


def evaluate_price_below(threshold: float, current_price: float) -> bool:
    """Fire when current price ≤ threshold."""
    return current_price <= threshold


def evaluate_percent_change(
    threshold_pct: float, old_price: float, current_price: float
) -> bool:
    """Fire when |Δ| over the window ≥ threshold_pct (in percent units).

    Symmetric: a 5% drop and a 5% rise both fire a "5% change" alert.
    """
    if old_price <= 0:
        return False
    change_pct = abs((current_price - old_price) / old_price * 100.0)
    return change_pct >= threshold_pct


def evaluate_volume_spike(
    threshold_multiplier: float, baseline_volume: float, recent_volume: float
) -> bool:
    """Fire when recent_volume ≥ baseline_volume × threshold_multiplier.

    Baseline is typically the average per-window volume over the
    preceding lookback. Multiplier=2.0 means "2× normal".
    """
    if baseline_volume <= 0:
        return False
    return recent_volume >= baseline_volume * threshold_multiplier
