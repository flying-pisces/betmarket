from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from typing import Optional
from app.core.database import get_db
from app.models.user import User, SubscriptionTier
from app.models.signal import Signal, SignalType
from app.schemas.market import SignalResponse
from app.api.deps import get_current_user, require_pro

router = APIRouter(prefix="/signals", tags=["signals"])


@router.get("", response_model=list[SignalResponse])
async def list_signals(
    signal_type: Optional[str] = None,
    limit: int = Query(default=20, le=100),
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """
    List recent signals across all markets.
    Free: 3 signals/day, pro signals excluded.
    Pro: 20 signals/day, all types.
    Institutional: unlimited.
    """
    # Check daily limit for free users
    if user.tier == SubscriptionTier.FREE:
        if user.signals_viewed_today >= user.signals_daily_limit():
            raise HTTPException(
                status_code=429,
                detail=f"Daily signal limit reached ({user.signals_daily_limit()}/day on Free). Upgrade to Pro for 20/day.",
            )
        # Free users only see volume spike signals (not financial correlation signals)
        stmt = (
            select(Signal)
            .where(Signal.signal_type == SignalType.VOLUME_SPIKE)
            .order_by(desc(Signal.created_at))
            .limit(3)
        )
    else:
        stmt = select(Signal).order_by(desc(Signal.created_at))

        if signal_type:
            try:
                stmt = stmt.where(Signal.signal_type == SignalType(signal_type))
            except ValueError:
                raise HTTPException(status_code=400, detail=f"Unknown signal type: {signal_type}")

        if user.tier == SubscriptionTier.PRO:
            stmt = stmt.limit(min(limit, 20)).offset(offset)
        else:
            stmt = stmt.limit(limit).offset(offset)

    result = await db.execute(stmt)
    signals = result.scalars().all()
    return [SignalResponse.model_validate(s) for s in signals]


@router.get("/fed-policy", response_model=list[SignalResponse])
async def fed_policy_signals(
    limit: int = Query(default=10, le=50),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_pro),
):
    """
    FOMC/Fed rate decision signals — our highest-value product.
    Includes financial impact breakdown per signal.
    Pro+ only.
    """
    stmt = (
        select(Signal)
        .where(Signal.signal_type == SignalType.FED_POLICY_SIGNAL)
        .order_by(desc(Signal.created_at))
        .limit(limit)
    )
    result = await db.execute(stmt)
    signals = result.scalars().all()
    return [SignalResponse.model_validate(s) for s in signals]
