import enum
import uuid
from datetime import datetime
from decimal import Decimal
from sqlalchemy import String, DateTime, Enum, Numeric, Text, ForeignKey, Boolean
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID, JSONB
from app.core.database import Base


class SignalType(str, enum.Enum):
    # Market intelligence signals
    VOLUME_SPIKE = "volume_spike"           # 24h volume surged >3x rolling avg
    LIQUIDITY_SURGE = "liquidity_surge"     # Big liquidity injection
    PRICE_MOVE = "price_move"              # Probability shifted >10pp in 24h
    HIGH_CONVICTION = "high_conviction"    # Extreme prob (>85% or <15%) on major market

    # Financial correlation signals
    FED_POLICY_SIGNAL = "fed_policy"       # FOMC market → rates/bonds/SPY impact
    ECON_INDICATOR = "econ_indicator"      # CPI/NFP market → sector/index impact
    ELECTION_TRADE = "election_trade"      # Political market → sector rotation signal
    GEOPOLITICAL = "geopolitical"          # Geopo event → commodity/sector impact


class Signal(Base):
    __tablename__ = "signals"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    market_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("markets.id"), nullable=False, index=True)

    signal_type: Mapped[SignalType] = mapped_column(Enum(SignalType), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)

    # The core insight: what financial assets does this affect?
    # e.g. {"ticker": "TLT", "direction": "bearish", "rationale": "Higher rates = bond selloff"}
    financial_impact: Mapped[list] = mapped_column(JSONB, nullable=True)

    # Signal strength metrics
    confidence_score: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=True)  # 0.0 - 1.0
    magnitude: Mapped[Decimal] = mapped_column(Numeric(10, 4), nullable=True)  # e.g. volume ratio

    # Snapshot at time of signal
    yes_price_at_signal: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=True)
    volume_24h_at_signal: Mapped[Decimal] = mapped_column(Numeric(20, 2), nullable=True)

    # Lifecycle
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)  # cleared when stale

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
