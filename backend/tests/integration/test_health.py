"""Smoke test for the meta routes — /health and /ready.

`/health` is called directly without spinning up the full ASGI app
because that would also invoke the lifespan (Redis + ingestor +
scheduler), which is exactly the integration plumbing we don't want
to require in a unit-test environment.

`/ready` is *not* covered here because it does real DB + Redis I/O;
test it via `docker compose up && curl :8000/ready`.
"""
from __future__ import annotations

import os


async def test_health_returns_ok() -> None:
    # Provide a stub env var so the module-level Settings() succeeds.
    # conftest.py also does this, but doubling-up makes this test
    # robust against pytest collection order.
    os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:x@x/x")

    from app.api.rest.meta import health

    result = await health()
    assert result == {"status": "ok"}
