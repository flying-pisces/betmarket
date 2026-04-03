"""
Stripe billing integration.

Pricing:
  - Free: $0 — 3 signals/day, top 10 markets, no financial correlations
  - Pro: $39/month — 20 signals/day, all markets, financial impact layer, email alerts
  - Institutional: $299/month — unlimited, API access, webhooks, historical data
"""
import stripe
from fastapi import APIRouter, Depends, HTTPException, Request, Header
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.core.config import settings
from app.core.database import get_db
from app.models.user import User, SubscriptionTier
from app.api.deps import get_current_user

stripe.api_key = settings.STRIPE_SECRET_KEY

router = APIRouter(prefix="/billing", tags=["billing"])

TIER_PRICE_MAP = {
    "pro": settings.STRIPE_PRICE_PRO,
    "institutional": settings.STRIPE_PRICE_INSTITUTIONAL,
}

PRICE_TO_TIER = {
    settings.STRIPE_PRICE_PRO: SubscriptionTier.PRO,
    settings.STRIPE_PRICE_INSTITUTIONAL: SubscriptionTier.INSTITUTIONAL,
}


@router.post("/checkout")
async def create_checkout_session(
    tier: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create a Stripe checkout session to upgrade subscription."""
    if tier not in TIER_PRICE_MAP:
        raise HTTPException(status_code=400, detail=f"Unknown tier: {tier}. Choose 'pro' or 'institutional'.")

    price_id = TIER_PRICE_MAP[tier]
    if not price_id:
        raise HTTPException(status_code=503, detail="Billing not configured")

    # Create or retrieve Stripe customer
    if not user.stripe_customer_id:
        customer = stripe.Customer.create(email=user.email, name=user.full_name)
        user.stripe_customer_id = customer.id
        db.add(user)
        await db.commit()

    session = stripe.checkout.Session.create(
        customer=user.stripe_customer_id,
        payment_method_types=["card"],
        line_items=[{"price": price_id, "quantity": 1}],
        mode="subscription",
        success_url="https://betmarket.io/dashboard?upgraded=true",
        cancel_url="https://betmarket.io/pricing",
        metadata={"user_id": str(user.id), "tier": tier},
    )

    return {"checkout_url": session.url}


@router.post("/portal")
async def customer_portal(
    user: User = Depends(get_current_user),
):
    """Create a Stripe customer portal session to manage subscription."""
    if not user.stripe_customer_id:
        raise HTTPException(status_code=400, detail="No billing account found")

    session = stripe.billing_portal.Session.create(
        customer=user.stripe_customer_id,
        return_url="https://betmarket.io/dashboard",
    )
    return {"portal_url": session.url}


@router.post("/webhook")
async def stripe_webhook(
    request: Request,
    stripe_signature: str = Header(None),
    db: AsyncSession = Depends(get_db),
):
    """Handle Stripe webhook events to update subscription status."""
    body = await request.body()

    try:
        event = stripe.Webhook.construct_event(
            body, stripe_signature, settings.STRIPE_WEBHOOK_SECRET
        )
    except stripe.error.SignatureVerificationError:
        raise HTTPException(status_code=400, detail="Invalid webhook signature")

    event_type = event["type"]
    data = event["data"]["object"]

    if event_type == "checkout.session.completed":
        user_id = data["metadata"].get("user_id")
        tier_name = data["metadata"].get("tier")
        subscription_id = data.get("subscription")

        if user_id and tier_name:
            result = await db.execute(select(User).where(User.id == user_id))
            user = result.scalar_one_or_none()
            if user:
                user.tier = SubscriptionTier(tier_name)
                user.stripe_subscription_id = subscription_id
                db.add(user)
                await db.commit()

    elif event_type in ("customer.subscription.deleted", "customer.subscription.paused"):
        # Downgrade to free on cancellation
        customer_id = data.get("customer")
        result = await db.execute(select(User).where(User.stripe_customer_id == customer_id))
        user = result.scalar_one_or_none()
        if user:
            user.tier = SubscriptionTier.FREE
            user.stripe_subscription_id = None
            db.add(user)
            await db.commit()

    return {"received": True}
