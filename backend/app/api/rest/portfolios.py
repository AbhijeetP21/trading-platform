"""REST endpoints for portfolios + positions + live P&L."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

from app.api.deps import RedisDep, SessionDep
from app.repositories import portfolio_repo
from app.schemas.portfolio import (
    PortfolioCreate,
    PortfolioOut,
    PortfolioPnL,
    PositionCreate,
    PositionOut,
)
from app.services import portfolio_service

router = APIRouter(prefix="/api/portfolio", tags=["portfolio"])


@router.get("", response_model=list[PortfolioOut])
async def list_portfolios(session: SessionDep) -> list[PortfolioOut]:
    rows = await portfolio_repo.list_portfolios(session)
    return [PortfolioOut.model_validate(r) for r in rows]


@router.post(
    "", response_model=PortfolioOut, status_code=status.HTTP_201_CREATED
)
async def create_portfolio(
    payload: PortfolioCreate, session: SessionDep
) -> PortfolioOut:
    p = await portfolio_repo.create_portfolio(
        session, payload.name, payload.description
    )
    return PortfolioOut.model_validate(p)


@router.get("/{portfolio_id}", response_model=PortfolioOut)
async def get_portfolio(
    portfolio_id: int, session: SessionDep
) -> PortfolioOut:
    p = await portfolio_repo.get_portfolio(session, portfolio_id)
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "portfolio not found")
    return PortfolioOut.model_validate(p)


@router.delete(
    "/{portfolio_id}", status_code=status.HTTP_204_NO_CONTENT
)
async def delete_portfolio(
    portfolio_id: int, session: SessionDep
) -> None:
    ok = await portfolio_repo.delete_portfolio(session, portfolio_id)
    if not ok:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "portfolio not found")


@router.post(
    "/{portfolio_id}/positions",
    response_model=PositionOut,
    status_code=status.HTTP_201_CREATED,
)
async def add_position(
    portfolio_id: int, payload: PositionCreate, session: SessionDep
) -> PositionOut:
    if await portfolio_repo.get_portfolio(session, portfolio_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "portfolio not found")
    pos = await portfolio_repo.create_position(
        session,
        portfolio_id,
        payload.symbol.upper(),
        payload.quantity,
        payload.avg_cost,
    )
    return PositionOut.model_validate(pos)


@router.get("/{portfolio_id}/positions", response_model=PortfolioPnL)
async def get_positions_with_pnl(
    portfolio_id: int, session: SessionDep, redis: RedisDep
) -> PortfolioPnL:
    pnl = await portfolio_service.mark_to_market(session, redis, portfolio_id)
    if pnl is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "portfolio not found")
    return pnl
