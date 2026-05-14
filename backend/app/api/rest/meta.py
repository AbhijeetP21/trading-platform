"""Liveness + readiness endpoints.

Kept in its own router so they live alongside other REST routes
rather than being bolted onto `main.py`. Discoverable in OpenAPI
under the `meta` tag.

The split between /health and /ready follows the Kubernetes
convention:
  * /health — process is alive (responding). No external deps.
    Compose / k8s use this as the liveness probe; failing it
    means "restart the container".
  * /ready  — process is ready to serve traffic. Verifies DB and
    Redis. Compose's depends_on `service_healthy` and k8s
    readinessProbe should target this. Failing it means
    "don't route new traffic" but don't restart.
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import text

from app.api.deps import RedisDep, SessionDep

router = APIRouter(tags=["meta"])


@router.get("/health")
async def health() -> dict[str, str]:
    """Liveness probe — process is alive. No external deps."""
    return {"status": "ok"}


@router.get("/ready")
async def ready(session: SessionDep, redis: RedisDep) -> dict[str, str]:
    """Readiness probe — verifies DB and Redis are reachable.

    Returns 503 if either dependency is unavailable. The compose
    healthcheck and k8s readinessProbe should target this rather
    than `/health` so the frontend isn't released until the backend
    can actually serve real traffic.
    """
    try:
        await session.execute(text("SELECT 1"))
    except Exception as exc:  # noqa: BLE001 — surface any DB failure
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            f"database unavailable: {type(exc).__name__}",
        ) from exc

    try:
        pong = await redis.ping()
    except Exception as exc:  # noqa: BLE001 — surface any Redis failure
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            f"redis unavailable: {type(exc).__name__}",
        ) from exc

    if not pong:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "redis ping returned falsy"
        )

    return {"status": "ready"}
