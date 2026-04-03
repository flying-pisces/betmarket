"""
Background worker: sync markets from Polymarket and Kalshi.

Scheduled via Celery beat:
  - Every 5 minutes: sync high-priority markets (FED, ECON categories)
  - Every 15 minutes: sync all active markets
  - Every hour: full refresh + signal generation

Usage:
  celery -A app.workers.celery_app worker --loglevel=info
  celery -A app.workers.celery_app beat --loglevel=info
"""
import logging
from datetime import datetime
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from app.core.database import AsyncSessionLocal
from app.models.market import Market, MarketPlatform
from app.models.signal import Signal
from app.services.polymarket import PolymarketClient
from app.services.kalshi import KalshiClient
from app.services.signal_engine import SignalEngine

logger = logging.getLogger(__name__)


async def sync_polymarket_markets() -> int:
    """Fetch and upsert active Polymarket markets. Returns count synced."""
    client = PolymarketClient()
    engine = SignalEngine()
    synced = 0

    try:
        raw_markets = await client.get_markets(limit=200)
        if not raw_markets:
            logger.warning("Polymarket returned 0 markets")
            return 0

        async with AsyncSessionLocal() as session:
            for raw in raw_markets:
                try:
                    normalized = client.normalize(raw)
                    external_id = normalized.pop("external_id")
                    platform = normalized.pop("platform")

                    # Fetch existing to check for changes (for signal generation)
                    stmt = select(Market).where(
                        Market.platform == MarketPlatform.POLYMARKET,
                        Market.external_id == external_id,
                    )
                    result = await session.execute(stmt)
                    existing = result.scalar_one_or_none()

                    prev_snapshot = None
                    if existing:
                        prev_snapshot = {
                            "yes_price": existing.yes_price,
                            "volume_24h": existing.volume_24h,
                        }

                    # Upsert
                    values = {
                        "platform": MarketPlatform.POLYMARKET,
                        "external_id": external_id,
                        "last_synced_at": datetime.utcnow(),
                        **normalized,
                    }
                    stmt = pg_insert(Market).values(**values).on_conflict_do_update(
                        index_elements=["platform", "external_id"],
                        set_={k: v for k, v in values.items() if k not in ("platform", "external_id", "created_at")},
                    ).returning(Market)
                    result = await session.execute(stmt)
                    market = result.scalar_one()

                    # Generate signals if we have a previous snapshot
                    if prev_snapshot:
                        candidates = engine.analyze(market, prev_snapshot)
                        for c in candidates:
                            signal = Signal(
                                market_id=market.id,
                                signal_type=c.signal_type,
                                title=c.title,
                                body=c.body,
                                financial_impact=c.financial_impact,
                                confidence_score=c.confidence,
                                magnitude=c.magnitude,
                                yes_price_at_signal=market.yes_price,
                                volume_24h_at_signal=market.volume_24h,
                            )
                            session.add(signal)

                    synced += 1

                except Exception as e:
                    logger.error(f"Error processing Polymarket market: {e}", exc_info=True)
                    continue

            await session.commit()

    finally:
        await client.close()

    logger.info(f"Synced {synced} Polymarket markets")
    return synced


async def sync_kalshi_markets() -> int:
    """Fetch and upsert all open Kalshi markets. Returns count synced."""
    client = KalshiClient()
    engine = SignalEngine()
    synced = 0

    try:
        raw_markets = await client.get_all_open_markets()
        if not raw_markets:
            logger.warning("Kalshi returned 0 markets")
            return 0

        async with AsyncSessionLocal() as session:
            for raw in raw_markets:
                try:
                    normalized = client.normalize(raw)
                    external_id = normalized.pop("external_id")
                    platform = normalized.pop("platform")

                    # Skip if no meaningful volume
                    if float(normalized.get("volume_24h") or 0) < 100:
                        continue

                    stmt = select(Market).where(
                        Market.platform == MarketPlatform.KALSHI,
                        Market.external_id == external_id,
                    )
                    result = await session.execute(stmt)
                    existing = result.scalar_one_or_none()

                    prev_snapshot = None
                    if existing:
                        prev_snapshot = {
                            "yes_price": existing.yes_price,
                            "volume_24h": existing.volume_24h,
                        }

                    values = {
                        "platform": MarketPlatform.KALSHI,
                        "external_id": external_id,
                        "last_synced_at": datetime.utcnow(),
                        **normalized,
                    }
                    stmt = pg_insert(Market).values(**values).on_conflict_do_update(
                        index_elements=["platform", "external_id"],
                        set_={k: v for k, v in values.items() if k not in ("platform", "external_id", "created_at")},
                    ).returning(Market)
                    result = await session.execute(stmt)
                    market = result.scalar_one()

                    if prev_snapshot:
                        candidates = engine.analyze(market, prev_snapshot)
                        for c in candidates:
                            signal = Signal(
                                market_id=market.id,
                                signal_type=c.signal_type,
                                title=c.title,
                                body=c.body,
                                financial_impact=c.financial_impact,
                                confidence_score=c.confidence,
                                magnitude=c.magnitude,
                                yes_price_at_signal=market.yes_price,
                                volume_24h_at_signal=market.volume_24h,
                            )
                            session.add(signal)

                    synced += 1

                except Exception as e:
                    logger.error(f"Error processing Kalshi market {raw.get('ticker')}: {e}", exc_info=True)
                    continue

            await session.commit()

    finally:
        await client.close()

    logger.info(f"Synced {synced} Kalshi markets")
    return synced
