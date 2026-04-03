from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, func
from typing import Optional
from app.core.database import get_db
from app.models.user import User, SubscriptionTier
from app.models.market import Market, MarketPlatform, MarketCategory
from app.models.signal import Signal
from app.schemas.market import MarketResponse, SignalResponse
from app.api.deps import get_current_user

router = APIRouter(prefix="/markets", tags=["markets"])


@router.get("", response_model=list[MarketResponse])
async def list_markets(
    platform: Optional[str] = None,
    category: Optional[str] = None,
    min_volume: Optional[float] = None,
    limit: int = Query(default=50, le=200),
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """
    List prediction markets. Free tier: top 10 by volume, delayed.
    Pro+: real-time, full list, filterable.
    """
    stmt = select(Market).where(Market.is_active == True)

    if platform:
        try:
            stmt = stmt.where(Market.platform == MarketPlatform(platform))
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Unknown platform: {platform}")

    if category:
        try:
            stmt = stmt.where(Market.category == MarketCategory(category))
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Unknown category: {category}")

    if min_volume:
        stmt = stmt.where(Market.volume_24h >= min_volume)

    stmt = stmt.order_by(desc(Market.volume_24h))

    # Free tier: max 10 results
    if user.tier == SubscriptionTier.FREE:
        stmt = stmt.limit(10).offset(0)
    else:
        stmt = stmt.limit(limit).offset(offset)

    result = await db.execute(stmt)
    markets = result.scalars().all()
    return [MarketResponse.model_validate(m) for m in markets]


@router.get("/{market_id}", response_model=MarketResponse)
async def get_market(
    market_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    result = await db.execute(select(Market).where(Market.id == market_id))
    market = result.scalar_one_or_none()
    if not market:
        raise HTTPException(status_code=404, detail="Market not found")
    return MarketResponse.model_validate(market)


@router.get("/{market_id}/signals", response_model=list[SignalResponse])
async def get_market_signals(
    market_id: str,
    limit: int = Query(default=20, le=100),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Get signals for a specific market. Pro+ only."""
    if user.tier == SubscriptionTier.FREE:
        raise HTTPException(status_code=402, detail="Signal history requires Pro subscription")

    stmt = (
        select(Signal)
        .where(Signal.market_id == market_id)
        .order_by(desc(Signal.created_at))
        .limit(limit)
    )
    result = await db.execute(stmt)
    signals = result.scalars().all()
    return [SignalResponse.model_validate(s) for s in signals]
