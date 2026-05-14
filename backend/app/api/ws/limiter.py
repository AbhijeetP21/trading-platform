"""Global cap on concurrent WebSocket connections.

A simple in-process counter — adequate because the backend runs as a
single uvicorn process and asyncio is single-threaded, so increments
and reads are atomic between ``await`` points. If we ever go
multi-replica the limit would need to move into Redis.

Capacity is per-process. At spec scale (~10 symbols × dozens of
viewers) 200 is generous; raise the constant if you grow that.
"""
from __future__ import annotations

_MAX = 200
_count = 0


def acquire() -> bool:
    """Try to claim a connection slot.

    Returns ``True`` on success — caller must invoke :func:`release`
    in a ``finally`` block. Returns ``False`` when at capacity; caller
    should ``websocket.close(code=1013, reason="...")`` and bail.
    """
    global _count
    if _count >= _MAX:
        return False
    _count += 1
    return True


def release() -> None:
    """Free a connection slot. Idempotent on over-release."""
    global _count
    _count = max(0, _count - 1)


def active_count() -> int:
    """Currently held slots — useful for /metrics or ad-hoc debugging."""
    return _count


def capacity() -> int:
    return _MAX
