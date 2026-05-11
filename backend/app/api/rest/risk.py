"""Risk REST endpoints — latest metrics + history."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import RedisDep, SessionDep
from app.core.config import settings
from app.repositories import portfolio_repo, risk_repo
from app.schemas.risk import RiskMetrics, RiskSnapshotOut
from app.services.risk_service import compute_risk

router = APIRouter(prefix="/api/portfolio", tags=["risk"])


@router.get("/{portfolio_id}/risk", response_model=RiskMetrics)
async def get_risk(
    portfolio_id: int,
    session: SessionDep,
    redis: RedisDep,
    fresh: bool = Query(
        False, description="Recompute on-demand instead of reading the last snapshot"
    ),
) -> RiskMetrics:
    """Latest risk metrics for a portfolio."""
    if await portfolio_repo.get_portfolio(session, portfolio_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "portfolio not found")

    if fresh:
        metrics = await compute_risk(session, redis, portfolio_id)
        # compute_risk only returns None for unknown portfolios, which
        # we already checked, so the assertion is purely defensive.
        assert metrics is not None
        return metrics

    snap = await risk_repo.get_latest(session, portfolio_id)
    if snap is None:
        # No persisted snapshot yet — fall through to on-demand compute.
        metrics = await compute_risk(session, redis, portfolio_id)
        assert metrics is not None
        return metrics

    return RiskMetrics(
        portfolio_id=snap.portfolio_id,
        var_95=float(snap.var_95) if snap.var_95 is not None else None,
        var_99=float(snap.var_99) if snap.var_99 is not None else None,
        sharpe=float(snap.sharpe) if snap.sharpe is not None else None,
        max_drawdown=float(snap.max_drawdown) if snap.max_drawdown is not None else None,
        beta=float(snap.beta) if snap.beta is not None else None,
        calculated_at=snap.calculated_at,
        lookback_days=settings.RISK_LOOKBACK_DAYS,
    )


@router.get(
    "/{portfolio_id}/risk/history", response_model=list[RiskSnapshotOut]
)
async def get_risk_history(
    portfolio_id: int,
    session: SessionDep,
    days: int = Query(7, ge=1, le=90),
) -> list[RiskSnapshotOut]:
    if await portfolio_repo.get_portfolio(session, portfolio_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "portfolio not found")
    snaps = await risk_repo.get_history(session, portfolio_id, days)
    return [RiskSnapshotOut.model_validate(s) for s in snaps]
