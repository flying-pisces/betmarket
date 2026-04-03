"""
Polymarket data ingestion service.

Polymarket exposes two endpoints:
  - CLOB API (clob.polymarket.com): order books, trades, market data
  - Gamma API (gamma-api.polymarket.com): market metadata, categories

No auth required. Data is freely accessible.
U.S. users cannot trade, but reading data is unrestricted.
"""
import httpx
import logging
from decimal import Decimal
from typing import Optional
from app.core.config import settings
from app.models.market import MarketCategory

logger = logging.getLogger(__name__)

# Volume threshold to be considered "significant"
MIN_VOLUME_24H = 50_000  # $50k in 24h
MIN_LIQUIDITY = 10_000   # $10k in pool


# Maps Polymarket tag slugs → our MarketCategory
TAG_TO_CATEGORY: dict[str, MarketCategory] = {
    "fed": MarketCategory.FED_POLICY,
    "federal-reserve": MarketCategory.FED_POLICY,
    "interest-rates": MarketCategory.FED_POLICY,
    "inflation": MarketCategory.ECONOMIC_INDICATOR,
    "cpi": MarketCategory.ECONOMIC_INDICATOR,
    "gdp": MarketCategory.ECONOMIC_INDICATOR,
    "unemployment": MarketCategory.ECONOMIC_INDICATOR,
    "jobs": MarketCategory.ECONOMIC_INDICATOR,
    "elections": MarketCategory.ELECTION,
    "politics": MarketCategory.ELECTION,
    "geopolitics": MarketCategory.GEOPOLITICAL,
    "ukraine": MarketCategory.GEOPOLITICAL,
    "middle-east": MarketCategory.GEOPOLITICAL,
    "crypto": MarketCategory.CRYPTO,
    "bitcoin": MarketCategory.CRYPTO,
}

# Financial tickers correlated with certain categories
CATEGORY_TO_TICKERS: dict[MarketCategory, list[str]] = {
    MarketCategory.FED_POLICY: ["SPY", "TLT", "GLD", "UUP", "QQQ"],
    MarketCategory.ECONOMIC_INDICATOR: ["SPY", "TLT", "VXX"],
    MarketCategory.ELECTION: ["SPY", "XLE", "XLF", "GEO", "DJT"],
    MarketCategory.GEOPOLITICAL: ["GLD", "USO", "UNG", "LMT", "RTX"],
    MarketCategory.CRYPTO: ["MSTR", "COIN", "IBIT"],
}


class PolymarketClient:
    def __init__(self):
        self.clob = httpx.AsyncClient(
            base_url=settings.POLYMARKET_CLOB_URL,
            timeout=30.0,
        )
        self.gamma = httpx.AsyncClient(
            base_url=settings.POLYMARKET_GAMMA_URL,
            timeout=30.0,
        )

    async def close(self):
        await self.clob.aclose()
        await self.gamma.aclose()

    async def get_markets(
        self,
        limit: int = 100,
        offset: int = 0,
        active: bool = True,
        min_volume: float = MIN_VOLUME_24H,
    ) -> list[dict]:
        """Fetch active markets sorted by volume from Gamma API."""
        try:
            resp = await self.gamma.get("/markets", params={
                "limit": limit,
                "offset": offset,
                "active": str(active).lower(),
                "closed": "false",
                "order": "volume24hr",
                "ascending": "false",
            })
            resp.raise_for_status()
            markets = resp.json()

            # Filter by minimum volume
            filtered = [
                m for m in markets
                if float(m.get("volume24hr") or 0) >= min_volume
            ]
            return filtered

        except httpx.HTTPError as e:
            logger.error(f"Polymarket Gamma API error: {e}")
            return []

    async def get_market_detail(self, condition_id: str) -> Optional[dict]:
        """Get detailed market data including order book from CLOB API."""
        try:
            resp = await self.clob.get(f"/markets/{condition_id}")
            resp.raise_for_status()
            return resp.json()
        except httpx.HTTPError as e:
            logger.error(f"Polymarket CLOB market detail error for {condition_id}: {e}")
            return None

    async def get_market_trades(self, condition_id: str, limit: int = 50) -> list[dict]:
        """Get recent trades for a market."""
        try:
            resp = await self.clob.get("/trades", params={
                "market": condition_id,
                "limit": limit,
            })
            resp.raise_for_status()
            return resp.json().get("data", [])
        except httpx.HTTPError as e:
            logger.error(f"Polymarket trades error for {condition_id}: {e}")
            return []

    def infer_category(self, market: dict) -> MarketCategory:
        """Infer our MarketCategory from Polymarket tags/title."""
        tags = [t.get("slug", "").lower() for t in market.get("tags", [])]
        title = market.get("question", "").lower()

        for tag in tags:
            if tag in TAG_TO_CATEGORY:
                return TAG_TO_CATEGORY[tag]

        # Fallback: keyword match on title
        for keyword, category in TAG_TO_CATEGORY.items():
            if keyword in title:
                return category

        return MarketCategory.OTHER

    def normalize(self, raw: dict) -> dict:
        """Normalize Gamma API market to our internal schema."""
        category = self.infer_category(raw)
        condition_id = raw.get("conditionId") or raw.get("id", "")
        tokens = raw.get("tokens", [])
        yes_token = next((t for t in tokens if t.get("outcome") == "Yes"), None)

        yes_price = None
        if yes_token:
            yes_price = Decimal(str(yes_token.get("price") or 0))

        return {
            "platform": "polymarket",
            "external_id": condition_id,
            "slug": raw.get("slug"),
            "title": raw.get("question", ""),
            "description": raw.get("description", ""),
            "category": category,
            "yes_price": yes_price,
            "no_price": (1 - yes_price) if yes_price is not None else None,
            "volume_24h": Decimal(str(raw.get("volume24hr") or 0)),
            "volume_total": Decimal(str(raw.get("volume") or 0)),
            "liquidity": Decimal(str(raw.get("liquidity") or 0)),
            "trader_count": int(raw.get("uniqueTraders24hr") or 0),
            "closes_at": raw.get("endDateIso"),
            "linked_tickers": CATEGORY_TO_TICKERS.get(category, []),
            "raw_data": raw,
        }
