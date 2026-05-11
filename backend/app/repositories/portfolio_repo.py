"""Portfolio + position CRUD."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Portfolio, Position


def _now() -> datetime:
    return datetime.now(timezone.utc)


async def create_portfolio(
    session: AsyncSession, name: str, description: str | None
) -> Portfolio:
    p = Portfolio(name=name, description=description, created_at=_now())
    session.add(p)
    await session.commit()
    await session.refresh(p)
    return p


async def get_portfolio(
    session: AsyncSession, portfolio_id: int
) -> Portfolio | None:
    return await session.get(Portfolio, portfolio_id)


async def list_portfolios(session: AsyncSession) -> list[Portfolio]:
    res = await session.execute(select(Portfolio).order_by(Portfolio.id))
    return list(res.scalars())


async def delete_portfolio(session: AsyncSession, portfolio_id: int) -> bool:
    p = await session.get(Portfolio, portfolio_id)
    if p is None:
        return False
    await session.delete(p)
    await session.commit()
    return True


async def get_positions(
    session: AsyncSession, portfolio_id: int
) -> list[Position]:
    res = await session.execute(
        select(Position)
        .where(Position.portfolio_id == portfolio_id)
        .order_by(Position.symbol)
    )
    return list(res.scalars())


async def create_position(
    session: AsyncSession,
    portfolio_id: int,
    symbol: str,
    quantity: Decimal,
    avg_cost: Decimal,
) -> Position:
    now = _now()
    pos = Position(
        portfolio_id=portfolio_id,
        symbol=symbol,
        quantity=quantity,
        avg_cost=avg_cost,
        created_at=now,
        updated_at=now,
    )
    session.add(pos)
    await session.commit()
    await session.refresh(pos)
    return pos


async def get_distinct_symbols(
    session: AsyncSession, portfolio_id: int
) -> list[str]:
    """Distinct symbols held by a portfolio — used by the WS endpoint
    to know which tick channels to subscribe to."""
    res = await session.execute(
        select(Position.symbol)
        .where(Position.portfolio_id == portfolio_id)
        .distinct()
    )
    return [row[0] for row in res.all()]
