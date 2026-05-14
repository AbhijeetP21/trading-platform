"""Tests for the small DB-layer utilities."""
from __future__ import annotations

from decimal import Decimal

from app.db.util import to_decimal


def test_none_returns_none():
    assert to_decimal(None) is None


def test_float_preserves_literal_digits():
    # The whole point of going through str(): Decimal(0.1) leaks the
    # IEEE-754 binary representation; Decimal(str(0.1)) does not.
    result = to_decimal(0.1)
    assert result == Decimal("0.1")
    # Sanity check that the leak we're avoiding is real.
    assert Decimal(0.1) != Decimal("0.1")


def test_zero_passes_through():
    assert to_decimal(0) == Decimal("0")
    assert to_decimal(0.0) == Decimal("0.0")


def test_int_input_handled():
    assert to_decimal(42) == Decimal("42")


def test_negative_values():
    assert to_decimal(-1.5) == Decimal("-1.5")


def test_string_input_handled():
    assert to_decimal("3.14159") == Decimal("3.14159")


def test_decimal_input_passes_through_identity():
    d = Decimal("1.2345")
    # Should be returned as-is rather than re-wrapped via str().
    assert to_decimal(d) is d


def test_large_value_no_precision_loss():
    # 18,4 NUMERIC max integer part = 14 digits; 99_999_999_999_999 fits.
    result = to_decimal(12_345_678_901_234.5678)
    assert result == Decimal("12345678901234.5678")
