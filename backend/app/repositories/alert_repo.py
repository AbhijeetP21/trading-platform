"""Alert CRUD."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Alert


def _now() -> datetime:
    return datetime.now(timezone.utc)


async def create_alert(
    session: AsyncSession,
    *,
    symbol: str,
    condition_type: str,
    threshold: Decimal,
    window_seconds: int | None,
) -> Alert:
    alert = Alert(
        symbol=symbol,
        condition_type=condition_type,
        threshold=threshold,
        window_seconds=window_seconds,
        is_active=True,
        triggered_at=None,
        created_at=_now(),
    )
    session.add(alert)
    await session.commit()
    await session.refresh(alert)
    return alert


async def list_alerts(
    session: AsyncSession, only_active: bool = False
) -> list[Alert]:
    stmt = select(Alert).order_by(Alert.id.desc())
    if only_active:
        stmt = stmt.where(Alert.is_active.is_(True))
    res = await session.execute(stmt)
    return list(res.scalars())


async def get_alert(session: AsyncSession, alert_id: int) -> Alert | None:
    return await session.get(Alert, alert_id)


async def delete_alert(session: AsyncSession, alert_id: int) -> bool:
    a = await session.get(Alert, alert_id)
    if a is None:
        return False
    await session.delete(a)
    await session.commit()
    return True


async def mark_triggered(
    session: AsyncSession, alert_id: int, triggered_at: datetime
) -> None:
    """Atomic transition: is_active=true → triggered_at=now, is_active=false.

    The WHERE filters out anyone who already fired this alert so a
    race between the evaluator and a manual delete is safe.
    """
    await session.execute(
        update(Alert)
        .where(Alert.id == alert_id, Alert.is_active.is_(True))
        .values(triggered_at=triggered_at, is_active=False)
    )
    await session.commit()


async def list_active_by_symbol(
    session: AsyncSession,
) -> dict[str, list[Alert]]:
    """All active alerts grouped by symbol — used by the evaluator
    to dispatch each incoming tick to relevant rules."""
    res = await session.execute(
        select(Alert).where(Alert.is_active.is_(True))
    )
    out: dict[str, list[Alert]] = {}
    for a in res.scalars():
        out.setdefault(a.symbol, []).append(a)
    return out
