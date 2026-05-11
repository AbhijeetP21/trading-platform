"""APScheduler job — recompute risk for every portfolio every 60s.

APScheduler runs in-process: no broker, no worker container. The job
itself spans an event-loop iteration; data fetching is async. If a run
overruns the next tick, APScheduler coalesces so we don't pile up.
"""
from __future__ import annotations

from datetime import datetime

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from loguru import logger

from app.db.session import SessionLocal
from app.pubsub.redis_client import get_redis
from app.repositories import portfolio_repo, risk_repo
from app.services.risk_service import compute_risk


async def recompute_all_portfolios() -> None:
    """Pass over all portfolios; per-portfolio errors are logged and
    swallowed so one bad portfolio doesn't poison the schedule."""
    redis = await get_redis()
    async with SessionLocal() as session:
        portfolios = await portfolio_repo.list_portfolios(session)

    for p in portfolios:
        try:
            async with SessionLocal() as session:
                metrics = await compute_risk(session, redis, p.id)
                if metrics is not None:
                    await risk_repo.save_snapshot(session, metrics)
            logger.debug("risk recomputed | portfolio={i}", i=p.id)
        except Exception as exc:  # noqa: BLE001
            logger.error(
                "risk recompute failed | portfolio={i} | err={e!r}",
                i=p.id, e=exc,
            )


def create_scheduler() -> AsyncIOScheduler:
    sched = AsyncIOScheduler()
    sched.add_job(
        recompute_all_portfolios,
        "interval",
        seconds=60,
        id="risk_recompute",
        # max_instances=1 + coalesce=True: if a run overruns, we don't
        # stack a second instance; if we fall behind by multiple ticks,
        # collapse them into one run.
        max_instances=1,
        coalesce=True,
        # Run once immediately on scheduler start; subsequent runs follow
        # the 60s interval. Default (next_run_time=None) would wait a
        # full minute before the first pass.
        next_run_time=datetime.now(),
    )
    return sched
