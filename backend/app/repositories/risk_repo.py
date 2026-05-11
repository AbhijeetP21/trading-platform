"""Risk snapshot persistence."""
from __future__ import annotations

from decimal import Decimal

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import RiskSnapshot
from app.schemas.risk import RiskMetrics


async def save_snapshot(
    session: AsyncSession, metrics: RiskMetrics
) -> RiskSnapshot:
    snap = RiskSnapshot(
        portfolio_id=metrics.portfolio_id,
        var_95=_dec(metrics.var_95),
        var_99=_dec(metrics.var_99),
        sharpe=_dec(metrics.sharpe),
        max_drawdown=_dec(metrics.max_drawdown),
        beta=_dec(metrics.beta),
        calculated_at=metrics.calculated_at,
    )
    session.add(snap)
    await session.commit()
    await session.refresh(snap)
    return snap


async def get_latest(
    session: AsyncSession, portfolio_id: int
) -> RiskSnapshot | None:
    res = await session.execute(
        select(RiskSnapshot)
        .where(RiskSnapshot.portfolio_id == portfolio_id)
        .order_by(desc(RiskSnapshot.calculated_at))
        .limit(1)
    )
    return res.scalar_one_or_none()


async def get_history(
    session: AsyncSession, portfolio_id: int, days: int = 7
) -> list[RiskSnapshot]:
    # `days * 24 * 60` would be the per-minute upper bound; the
    # scheduler runs every 60s so `days * 24 * 60` is the worst case.
    # Capped at a generous 5000 to keep payloads bounded.
    limit = min(days * 24 * 60, 5000)
    res = await session.execute(
        select(RiskSnapshot)
        .where(RiskSnapshot.portfolio_id == portfolio_id)
        .order_by(desc(RiskSnapshot.calculated_at))
        .limit(limit)
    )
    return list(reversed(list(res.scalars())))


def _dec(x: float | None) -> Decimal | None:
    if x is None:
        return None
    return Decimal(str(x))
