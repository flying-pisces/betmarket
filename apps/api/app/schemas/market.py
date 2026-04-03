from pydantic import BaseModel, field_serializer
from decimal import Decimal
from datetime import datetime
from typing import Optional, List
import uuid


class MarketResponse(BaseModel):
    id: uuid.UUID
    platform: str
    external_id: str
    title: str
    category: str
    yes_price: Optional[Decimal]
    no_price: Optional[Decimal]
    volume_24h: Optional[Decimal]
    volume_total: Optional[Decimal]
    liquidity: Optional[Decimal]
    trader_count: Optional[int]
    closes_at: Optional[datetime]
    linked_tickers: Optional[list]
    correlated_assets: Optional[dict]
    is_featured: bool
    last_synced_at: datetime

    model_config = {"from_attributes": True}

    @field_serializer("id")
    def serialize_id(self, v: uuid.UUID) -> str:
        return str(v)


class SignalResponse(BaseModel):
    id: uuid.UUID
    market_id: uuid.UUID
    signal_type: str
    title: str
    body: str
    financial_impact: Optional[list]
    confidence_score: Optional[Decimal]
    magnitude: Optional[Decimal]
    yes_price_at_signal: Optional[Decimal]
    volume_24h_at_signal: Optional[Decimal]
    created_at: datetime

    model_config = {"from_attributes": True}

    @field_serializer("id", "market_id")
    def serialize_uuids(self, v: uuid.UUID) -> str:
        return str(v)


class AlertSubscriptionRequest(BaseModel):
    market_id: Optional[str] = None
    category: Optional[str] = None
    signal_types: Optional[List[str]] = None
    min_volume_24h: Optional[float] = None
    min_liquidity: Optional[float] = None
    min_price_move_pct: Optional[float] = None
    channel: str = "email"
    webhook_url: Optional[str] = None
