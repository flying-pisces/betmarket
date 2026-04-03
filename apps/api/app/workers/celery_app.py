"""
Celery application configuration.

Beat schedule:
  - sync-high-priority: Every 5 min — Kalshi FOMC/CPI markets (highest value)
  - sync-all-markets: Every 15 min — all platforms
  - deliver-alerts: Every 2 min — check pending signals and send alerts
"""
import asyncio
from celery import Celery
from celery.schedules import crontab
from app.core.config import settings

celery_app = Celery(
    "betmarket",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    beat_schedule={
        "sync-kalshi-5min": {
            "task": "app.workers.tasks.sync_kalshi",
            "schedule": 300,  # every 5 minutes
        },
        "sync-polymarket-15min": {
            "task": "app.workers.tasks.sync_polymarket",
            "schedule": 900,  # every 15 minutes
        },
        "deliver-alerts-2min": {
            "task": "app.workers.tasks.deliver_pending_alerts",
            "schedule": 120,  # every 2 minutes
        },
    },
)
