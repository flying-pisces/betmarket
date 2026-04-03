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
from decimal import Decimal
from typing import Optional
from app.core.config import settings
from app.models.market import MarketCategory

logger = logging.getLogger(__name__)

# Kalshi ticker prefix → our category + correlated assets
KALSHI_SERIES_MAP: dict[str, dict] = {
    "FOMC": {
        "category": MarketCategory.FED_POLICY,
        "tickers": ["SPY", "TLT", "GLD", "UUP", "SHY", "QQQ"],
        "description": "Fed rate decision — correlates with rates, bonds, dollar, gold",
    },
    "CPI": {
        "category": MarketCategory.ECONOMIC_INDICATOR,
        "tickers": ["TLT", "TIP", "SPY", "XLB"],
        "description": "CPI print — correlates with TIPS, bonds, inflation-sensitive sectors",
    },
    "UNEMPL": {
        "category": MarketCategory.ECONOMIC_INDICATOR,
        "tickers": ["SPY", "TLT", "VXX"],
        "description": "Unemployment rate — correlates with broad market, bonds",
    },
    "GDP": {
        "category": MarketCategory.ECONOMIC_INDICATOR,
        "tickers": ["SPY", "IWM", "EEM"],
        "description": "GDP growth — correlates with broad market, small caps",
    },
    "RECESSION": {
        "category": MarketCategory.ECONOMIC_INDICATOR,
        "tickers": ["VXX", "SPY", "XLP", "XLY", "TLT"],
        "description": "Recession probability — key macro regime signal",
    },
    "PRES": {
        "category": MarketCategory.ELECTION,
        "tickers": ["XLE", "XLF", "GEO", "DJT"],
        "description": "Presidential election — sector rotation signal",
    },
}


class KalshiClient:
    def __init__(self):
        headers = {}
        if settings.KALSHI_API_KEY:
            headers["Authorization"] = f"Token {settings.KALSHI_API_KEY}"

        self.client = httpx.AsyncClient(
            base_url=settings.KALSHI_API_BASE_URL,
            headers=headers,
            timeout=30.0,
        )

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

    async def get_all_open_markets(self) -> list[dict]:
        """Paginate through all open Kalshi markets."""
        all_markets = []
        cursor = None

        while True:
            markets, cursor = await self.get_markets(cursor=cursor)
            all_markets.extend(markets)
            if not cursor or not markets:
                break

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

        yes_price = None
        if raw.get("yes_ask") is not None and raw.get("yes_bid") is not None:
            # Mid-price in cents → decimal probability
            yes_price = Decimal(str((raw["yes_bid"] + raw["yes_ask"]) / 2 / 100))

        volume_24h = Decimal(str(raw.get("volume_24h") or 0))
        open_interest = Decimal(str(raw.get("open_interest") or 0))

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
            "volume_total": Decimal(str(raw.get("volume") or 0)),
            "liquidity": open_interest,  # Kalshi uses open interest as liquidity proxy
            "open_interest": open_interest,
            "closes_at": raw.get("close_time"),
            "linked_tickers": meta.get("tickers", []),
            "raw_data": raw,
        }
