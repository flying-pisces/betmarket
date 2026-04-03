import enum
import uuid
from datetime import datetime
from sqlalchemy import String, Boolean, DateTime, Enum, Integer
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID
from app.core.database import Base


class SubscriptionTier(str, enum.Enum):
    FREE = "free"
    PRO = "pro"                    # $39/month — real-time alerts, 10 signals/day
    INSTITUTIONAL = "institutional"  # $299/month — full history, API, webhooks


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=True)

    # Subscription
    tier: Mapped[SubscriptionTier] = mapped_column(
        Enum(SubscriptionTier), default=SubscriptionTier.FREE, nullable=False
    )
    stripe_customer_id: Mapped[str] = mapped_column(String(255), nullable=True)
    stripe_subscription_id: Mapped[str] = mapped_column(String(255), nullable=True)
    subscription_ends_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)

    # Limits tracking (resets monthly)
    alerts_used_this_month: Mapped[int] = mapped_column(Integer, default=0)
    signals_viewed_today: Mapped[int] = mapped_column(Integer, default=0)

    # Status
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    email_notifications: Mapped[bool] = mapped_column(Boolean, default=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def alerts_limit(self) -> int:
        limits = {
            SubscriptionTier.FREE: 3,
            SubscriptionTier.PRO: 50,
            SubscriptionTier.INSTITUTIONAL: 10000,
        }
        return limits[self.tier]

    def signals_daily_limit(self) -> int:
        limits = {
            SubscriptionTier.FREE: 3,
            SubscriptionTier.PRO: 20,
            SubscriptionTier.INSTITUTIONAL: 10000,
        }
        return limits[self.tier]
