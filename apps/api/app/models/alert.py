import enum
import uuid
from datetime import datetime
from sqlalchemy import String, Boolean, DateTime, Enum, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID, JSONB
from app.core.database import Base


class AlertChannel(str, enum.Enum):
    EMAIL = "email"
    WEBHOOK = "webhook"     # Pro+
    IN_APP = "in_app"


class AlertSubscription(Base):
    """User's configured alert preferences."""
    __tablename__ = "alert_subscriptions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)

    # What to watch
    market_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("markets.id"), nullable=True)
    category: Mapped[str] = mapped_column(String(50), nullable=True)       # watch a whole category
    signal_types: Mapped[list] = mapped_column(JSONB, nullable=True)        # ["volume_spike", "fed_policy"]

    # Thresholds
    min_volume_24h: Mapped[float] = mapped_column(nullable=True)    # only alert if volume >= this
    min_liquidity: Mapped[float] = mapped_column(nullable=True)
    min_price_move_pct: Mapped[float] = mapped_column(nullable=True)  # alert on >X% prob move

    # Delivery
    channel: Mapped[AlertChannel] = mapped_column(Enum(AlertChannel), default=AlertChannel.EMAIL)
    webhook_url: Mapped[str] = mapped_column(String(2000), nullable=True)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class AlertDelivery(Base):
    """Record of every alert sent (for rate limiting and history)."""
    __tablename__ = "alert_deliveries"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    subscription_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("alert_subscriptions.id"), nullable=False)
    signal_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("signals.id"), nullable=False)

    channel: Mapped[AlertChannel] = mapped_column(Enum(AlertChannel), nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="pending")  # pending/sent/failed
    error: Mapped[str] = mapped_column(Text, nullable=True)

    sent_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
