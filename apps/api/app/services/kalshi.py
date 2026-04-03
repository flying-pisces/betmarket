"""
Kalshi data ingestion service.

Kalshi is the CFTC-regulated prediction market (designated contract market).
Their FOMC rate decision and CPI markets are the highest-value signals for
financial market correlation — the entire macro trading community watches these.

API requires a free account + API key.
Rate limit: 10 requests/sec on market data endpoints.

Key financial correlations for Kalshi markets:
  - FOMC-RATE-* markets → TLT (long bonds), SPY, UUP (dollar), GLD
  - CPI-* markets → TIPS (TIP ETF), TLT, sector rotation
  - Recession probability → VXX, SPY, XLY/XLP rotation
"""
import httpx
import logging
import asyncio
import time
import base64
from datetime import datetime
from decimal import Decimal
from typing import Optional
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from app.core.config import settings
from app.models.market import MarketCategory

logger = logging.getLogger(__name__)


def _parse_kalshi_dt(val) -> Optional[datetime]:
    """Parse Kalshi close_time (ISO string or epoch int) to datetime."""
    if not val:
        return None
    try:
        if isinstance(val, (int, float)):
            return datetime.utcfromtimestamp(val)
        return datetime.fromisoformat(str(val).rstrip("Z").replace("T", " "))
    except (ValueError, TypeError):
        return None


# Kalshi ticker prefix/series → our category + correlated financial assets
# These are the series confirmed active on api.elections.kalshi.com
KALSHI_SERIES_MAP: dict[str, dict] = {
    # Fed/Rates — highest financial correlation
    "FOMC": {
        "category": MarketCategory.FED_POLICY,
        "tickers": ["SPY", "TLT", "GLD", "UUP", "SHY", "QQQ"],
        "description": "Fed rate decision — correlates with rates, bonds, dollar, gold",
    },
    "DOLLARFED": {
        "category": MarketCategory.FED_POLICY,
        "tickers": ["FXE", "UUP", "TLT", "GLD"],
        "description": "FOMC decision → EUR/USD impact",
    },
    "KXTERMINALRATE": {
        "category": MarketCategory.FED_POLICY,
        "tickers": ["TLT", "SHY", "SPY", "GLD"],
        "description": "Fed terminal rate — correlates with long-duration bonds",
    },
    "KXFRM": {
        "category": MarketCategory.ECONOMIC_INDICATOR,
        "tickers": ["ITB", "XHB", "RDFN"],
        "description": "30-yr mortgage rate — homebuilder and housing ETF correlation",
    },
    # Inflation
    "CPI": {
        "category": MarketCategory.ECONOMIC_INDICATOR,
        "tickers": ["TLT", "TIP", "SPY", "XLB"],
        "description": "CPI print — correlates with TIPS, bonds, inflation-sensitive sectors",
    },
    "CPISHELTER": {
        "category": MarketCategory.ECONOMIC_INDICATOR,
        "tickers": ["TLT", "TIP", "SPY"],
        "description": "CPI shelter component — key Fed focus metric",
    },
    # Tariffs (most active financial topic in 2025-2026)
    "KXTARIFFRATEPRC": {
        "category": MarketCategory.GEOPOLITICAL,
        "tickers": ["FXI", "KWEB", "SPY", "XLI", "UUP"],
        "description": "China tariff rate — affects Chinese equities, industrials, dollar",
    },
    "KXTARIFFSMEX": {
        "category": MarketCategory.GEOPOLITICAL,
        "tickers": ["EWW", "SPY", "XLI"],
        "description": "Mexico tariffs — peso/EWW correlation",
    },
    # GDP/Recession
    "GDP": {
        "category": MarketCategory.ECONOMIC_INDICATOR,
        "tickers": ["SPY", "IWM", "EEM"],
        "description": "GDP growth — correlates with broad market, small caps",
    },
    "RECSS": {
        "category": MarketCategory.ECONOMIC_INDICATOR,
        "tickers": ["VXX", "SPY", "XLP", "XLY", "TLT"],
        "description": "Recession probability — key macro regime signal",
    },
    # Elections/Politics → sector rotation
    "PRES": {
        "category": MarketCategory.ELECTION,
        "tickers": ["XLE", "XLF", "GEO", "DJT"],
        "description": "Presidential election — sector rotation signal",
    },
    "SENAT": {
        "category": MarketCategory.ELECTION,
        "tickers": ["SPY", "XLF", "XLE"],
        "description": "Senate control — fiscal/tax policy implications",
    },
    # China
    "KXCHGDPYOY": {
        "category": MarketCategory.ECONOMIC_INDICATOR,
        "tickers": ["FXI", "EEM", "BABA", "SPY"],
        "description": "China GDP growth — EM equity correlation",
    },
    # Argentina
    "KXARINFLATIONM": {
        "category": MarketCategory.ECONOMIC_INDICATOR,
        "tickers": ["ARGT", "EWZ"],
        "description": "Argentina inflation — EM risk sentiment",
    },
}


class KalshiClient:
    def __init__(self):
        self._private_key = None
        if settings.KALSHI_PRIVATE_KEY_PATH:
            try:
                with open(settings.KALSHI_PRIVATE_KEY_PATH, "rb") as f:
                    self._private_key = serialization.load_pem_private_key(f.read(), password=None)
            except Exception as e:
                logger.error(f"Failed to load Kalshi private key: {e}")

        self.client = httpx.AsyncClient(
            base_url=settings.KALSHI_API_BASE_URL,
            timeout=30.0,
        )

    def _sign_request(self, method: str, path: str) -> dict:
        """Generate RSA-signed headers for Kalshi API authentication."""
        if not self._private_key or not settings.KALSHI_KEY_ID:
            return {}

        ts_ms = str(int(time.time() * 1000))
        message = f"{ts_ms}{method.upper()}{path}".encode("utf-8")
        signature = self._private_key.sign(message, padding.PKCS1v15(), hashes.SHA256())
        sig_b64 = base64.b64encode(signature).decode("utf-8")

        return {
            "KALSHI-ACCESS-KEY": settings.KALSHI_KEY_ID,
            "KALSHI-ACCESS-TIMESTAMP": ts_ms,
            "KALSHI-ACCESS-SIGNATURE": sig_b64,
        }

    async def close(self):
        await self.client.aclose()

    async def get_markets(
        self,
        status: str = "open",
        limit: int = 200,
        cursor: Optional[str] = None,
    ) -> tuple[list[dict], Optional[str]]:
        """
        Fetch markets from Kalshi.
        Returns (markets, next_cursor) for pagination.
        """
        params: dict = {"status": status, "limit": limit}
        if cursor:
            params["cursor"] = cursor

        try:
            # Market data is publicly accessible — no auth required for GET
            resp = await self.client.get("/markets", params=params)
            resp.raise_for_status()
            data = resp.json()
            return data.get("markets", []), data.get("cursor")
        except httpx.HTTPError as e:
            logger.error(f"Kalshi markets API error: {e}")
            return [], None

    async def get_market(self, ticker: str) -> Optional[dict]:
        """Get a single Kalshi market by ticker."""
        try:
            resp = await self.client.get(f"/markets/{ticker}")
            resp.raise_for_status()
            return resp.json().get("market")
        except httpx.HTTPError as e:
            logger.error(f"Kalshi market {ticker} error: {e}")
            return None

    async def get_market_history(self, ticker: str, period_seconds: int = 86400) -> list[dict]:
        """Get price history for correlation analysis."""
        try:
            resp = await self.client.get(f"/markets/{ticker}/history", params={
                "period_seconds": period_seconds,
            })
            resp.raise_for_status()
            return resp.json().get("history", [])
        except httpx.HTTPError as e:
            logger.error(f"Kalshi history {ticker} error: {e}")
            return []

    async def get_all_open_markets(self, max_pages: int = 10) -> list[dict]:
        """Paginate through open Kalshi markets with rate-limit delay."""
        all_markets = []
        cursor = None

        for _ in range(max_pages):
            markets, cursor = await self.get_markets(limit=100, cursor=cursor)
            all_markets.extend(markets)
            if not cursor or not markets:
                break
            await asyncio.sleep(0.5)  # 500ms between pages to respect rate limits

        return all_markets

    def get_series_meta(self, ticker: str) -> dict:
        """Look up series metadata by ticker prefix."""
        for prefix, meta in KALSHI_SERIES_MAP.items():
            if ticker.upper().startswith(prefix):
                return meta
        return {"category": MarketCategory.OTHER, "tickers": [], "description": ""}

    def normalize(self, raw: dict) -> dict:
        """Normalize Kalshi market to our internal schema."""
        ticker = raw.get("ticker", "")
        meta = self.get_series_meta(ticker)

        # Kalshi v2 API uses dollar-denominated fields with _dollars/_fp suffixes
        yes_price = None
        yes_ask = raw.get("yes_ask_dollars") or raw.get("yes_ask")
        yes_bid = raw.get("yes_bid_dollars") or raw.get("yes_bid")
        if yes_ask is not None and yes_bid is not None:
            try:
                # Dollar values are already 0-1 probabilities (e.g. 0.4500 = 45%)
                mid = (float(yes_ask) + float(yes_bid)) / 2
                yes_price = Decimal(str(min(max(mid, 0), 1)))
            except (ValueError, TypeError):
                pass

        volume_24h = Decimal(str(raw.get("volume_24h_fp") or raw.get("volume_24h") or 0))
        volume_total = Decimal(str(raw.get("volume_fp") or raw.get("volume") or 0))
        liquidity = Decimal(str(raw.get("liquidity_dollars") or raw.get("liquidity") or 0))
        open_interest = Decimal(str(raw.get("open_interest_fp") or raw.get("open_interest") or 0))

        return {
            "platform": "kalshi",
            "external_id": ticker,
            "slug": ticker.lower(),
            "title": raw.get("title", ""),
            "description": meta.get("description", ""),
            "category": meta["category"],
            "yes_price": yes_price,
            "no_price": (1 - yes_price) if yes_price is not None else None,
            "volume_24h": volume_24h,
            "volume_total": volume_total,
            "liquidity": liquidity,
            "open_interest": open_interest,
            "closes_at": _parse_kalshi_dt(raw.get("close_time") or raw.get("expiration_time")),
            "linked_tickers": meta.get("tickers", []),
            "raw_data": raw,
        }
