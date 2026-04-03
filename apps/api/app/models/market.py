import enum
import uuid
from datetime import datetime
from decimal import Decimal
from sqlalchemy import String, DateTime, Enum, Numeric, Integer, Boolean, Text, Index
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID, JSONB
from app.core.database import Base


class MarketPlatform(str, enum.Enum):
    POLYMARKET = "polymarket"
    KALSHI = "kalshi"
    MANIFOLD = "manifold"
    METACULUS = "metaculus"
    PREDICTIT = "predictit"


class MarketCategory(str, enum.Enum):
    FED_POLICY = "fed_policy"          # FOMC rate decisions — highest financial correlation
    ECONOMIC_INDICATOR = "economic"    # CPI, NFP, GDP, unemployment
    ELECTION = "election"              # Political markets
    GEOPOLITICAL = "geopolitical"      # Wars, treaties, sanctions
    CRYPTO = "crypto"                  # BTC/ETH price milestones
    SPORTS = "sports"
    OTHER = "other"


class Market(Base):
    __tablename__ = "markets"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Platform identity
    platform: Mapped[MarketPlatform] = mapped_column(Enum(MarketPlatform), nullable=False, index=True)
    external_id: Mapped[str] = mapped_column(String(255), nullable=False)  # platform's own ID
    slug: Mapped[str] = mapped_column(String(500), nullable=True)

    # Content
    title: Mapped[str] = mapped_column(String(1000), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=True)
    category: Mapped[MarketCategory] = mapped_column(Enum(MarketCategory), default=MarketCategory.OTHER, index=True)

    # Pricing (0-100 probability in cents/percent)
    yes_price: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=True)  # current YES probability
    no_price: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=True)

    # Volume & liquidity — key metrics for alerts
    volume_24h: Mapped[Decimal] = mapped_column(Numeric(20, 2), default=0)
    volume_total: Mapped[Decimal] = mapped_column(Numeric(20, 2), default=0)
    liquidity: Mapped[Decimal] = mapped_column(Numeric(20, 2), default=0)
    open_interest: Mapped[Decimal] = mapped_column(Numeric(20, 2), default=0)
    trader_count: Mapped[int] = mapped_column(Integer, default=0)

    # Resolution
    closes_at: Mapped[datetime] = mapped_column(DateTime, nullable=True, index=True)
    resolved_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    resolved_outcome: Mapped[str] = mapped_column(String(50), nullable=True)  # "YES" / "NO"

    # Flags
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    is_featured: Mapped[bool] = mapped_column(Boolean, default=False)

    # Financial asset correlations — stored as JSON for flexibility
    # e.g. {"SPY": 0.72, "TLT": -0.68, "GLD": 0.15}
    correlated_assets: Mapped[dict] = mapped_column(JSONB, nullable=True)

    # Linked financial ticker(s) for signal generation
    linked_tickers: Mapped[list] = mapped_column(JSONB, nullable=True)  # ["SPY", "QQQ"]

    # Raw snapshot from platform API
    raw_data: Mapped[dict] = mapped_column(JSONB, nullable=True)

    last_synced_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        Index("ix_markets_platform_external_id", "platform", "external_id", unique=True),
        Index("ix_markets_volume_24h", "volume_24h"),
        Index("ix_markets_liquidity", "liquidity"),
    )
