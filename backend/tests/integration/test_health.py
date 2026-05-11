"""Smoke test for the FastAPI app — exercises the /health route.

We call the route function directly rather than spinning up the full
ASGI app, because that would also invoke the lifespan (Redis +
ingestor + scheduler), which is exactly the integration plumbing
we don't want to require in a unit-test environment.

For a full live-stack test, run `docker compose up` and curl
http://localhost:8000/health.
"""
from __future__ import annotations

import pytest


async def test_health_returns_ok() -> None:
    # Imported inside the test so module-load-time settings (DATABASE_URL
    # required) don't break collection on CI runners without env vars.
    pytest.importorskip("pydantic_settings")
    import os

    # Provide the minimum env so app.core.config can import.
    os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:x@x/x")

    from app.main import health

    result = await health()
    assert result == {"status": "ok"}
