"""Celery tasks — thin wrappers around async sync functions."""
import asyncio
import logging
from app.workers.celery_app import celery_app
from app.workers.sync_markets import sync_polymarket_markets, sync_kalshi_markets

logger = logging.getLogger(__name__)


def run_async(coro):
    """Run an async function from a synchronous Celery task."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@celery_app.task(name="app.workers.tasks.sync_kalshi", bind=True, max_retries=3)
def sync_kalshi(self):
    try:
        count = run_async(sync_kalshi_markets())
        return {"synced": count, "platform": "kalshi"}
    except Exception as exc:
        logger.error(f"Kalshi sync failed: {exc}")
        raise self.retry(exc=exc, countdown=60)


@celery_app.task(name="app.workers.tasks.sync_polymarket", bind=True, max_retries=3)
def sync_polymarket(self):
    try:
        count = run_async(sync_polymarket_markets())
        return {"synced": count, "platform": "polymarket"}
    except Exception as exc:
        logger.error(f"Polymarket sync failed: {exc}")
        raise self.retry(exc=exc, countdown=60)


@celery_app.task(name="app.workers.tasks.deliver_pending_alerts")
def deliver_pending_alerts():
    """
    Check for undelivered signals and send alerts to subscribed users.
    Respects per-tier rate limits.
    TODO: implement alert delivery service
    """
    logger.info("Alert delivery task running (stub)")
    return {"delivered": 0}
