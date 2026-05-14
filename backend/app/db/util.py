"""Small DB-layer utilities."""
from __future__ import annotations

from decimal import Decimal


def to_decimal(x: float | int | str | Decimal | None) -> Decimal | None:
    """Convert a value to ``Decimal`` without the float→Decimal precision
    leak.

    ``Decimal(0.1)`` produces ``Decimal('0.1000000000000000055511151231...')``
    because the IEEE-754 binary representation of 0.1 is non-terminating.
    Going through ``str()`` first preserves the literal user-visible
    digits, which is what every storage path in this codebase wants.

    Returns ``None`` for ``None`` so call-sites can keep their NULL
    semantics without an extra guard.
    """
    if x is None:
        return None
    if isinstance(x, Decimal):
        return x
    return Decimal(str(x))
