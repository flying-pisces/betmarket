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
from datetime import datetime
from typing import Optional
from app.core.config import settings
from app.models.market import MarketCategory


def _parse_dt(val: Optional[str]) -> Optional[datetime]:
    """Parse ISO date or datetime string to datetime object."""
    if not val:
        return None
    try:
        # Handle both "2026-04-03" and "2026-04-03T12:00:00Z" formats
        val = val.rstrip("Z").replace("T", " ")
        if len(val) == 10:  # date only
            return datetime.strptime(val, "%Y-%m-%d")
        return datetime.fromisoformat(val)
    except (ValueError, AttributeError):
        return None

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

    async def get_clob_detail(self, condition_id: str) -> Optional[dict]:
        """
        Get real-time market data from CLOB API (no auth required).
        Returns token IDs, current prices, spread, and market status.
        Used to enrich Gamma API data with live order book prices.
        """
        try:
            resp = await self.clob.get(f"/markets/{condition_id}")
            resp.raise_for_status()
            return resp.json()
        except httpx.HTTPError as e:
            logger.error(f"Polymarket CLOB detail error for {condition_id}: {e}")
            return None

    async def get_price_history(self, condition_id: str, token_id: str, interval: str = "max") -> list[dict]:
        """
        Fetch CLOB price history for a specific token.
        Returns list of {t: unix_timestamp, p: price} dicts.

        Note: Only populated for markets with sustained CLOB activity.
        Sports/short-lived markets typically have empty history.
        For our platform, we build our own time series from sync cycles.

        interval options: 'max', '1d', '1w', '1m'
        """
        try:
            resp = await self.clob.get("/prices-history", params={
                "market": condition_id,
                "token_id": token_id,
                "interval": interval,
                "fidelity": 100,
            })
            resp.raise_for_status()
            return resp.json().get("history", [])
        except httpx.HTTPError as e:
            logger.error(f"Polymarket price history error for {condition_id}: {e}")
            return []

    async def get_midpoint(self, token_id: str) -> Optional[float]:
        """Get current mid-price for a token. No auth required."""
        try:
            resp = await self.clob.get("/midpoint", params={"token_id": token_id})
            resp.raise_for_status()
            return float(resp.json().get("mid") or 0)
        except httpx.HTTPError:
            return None

    async def get_events(self, limit: int = 50, min_volume: float = 100_000) -> list[dict]:
        """
        Fetch events (grouped market collections) from Gamma API.
        An event is a parent concept containing multiple markets.
        Example: '2026 FIFA World Cup' event → 64 country markets.
        Useful for surfacing related markets together in the UI.
        No auth required.
        """
        try:
            resp = await self.gamma.get("/events", params={
                "limit": limit,
                "active": "true",
                "order": "volume24hr",
                "ascending": "false",
            })
            resp.raise_for_status()
            events = resp.json()
            return [e for e in events if float(e.get("volume24hr") or e.get("volume") or 0) >= min_volume]
        except httpx.HTTPError as e:
            logger.error(f"Polymarket events error: {e}")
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
        condition_id = raw.get("conditionId") or str(raw.get("id", ""))

        # Price: try tokens first (binary markets), then fall back to bestBid/Ask or lastTradePrice
        yes_price = None
        tokens = raw.get("tokens") or []
        yes_token = next((t for t in tokens if t.get("outcome") == "Yes"), None)
        if yes_token and yes_token.get("price") is not None:
            yes_price = Decimal(str(yes_token["price"]))
        elif raw.get("lastTradePrice") is not None:
            yes_price = Decimal(str(raw["lastTradePrice"]))
        elif raw.get("bestBid") is not None and raw.get("bestAsk") is not None:
            yes_price = Decimal(str((raw["bestBid"] + raw["bestAsk"]) / 2))

        # Volume: prefer CLOB volume if available
        volume_24h = float(raw.get("volume24hrClob") or raw.get("volume24hr") or 0)
        liquidity_val = float(raw.get("liquidityClob") or raw.get("liquidity") or 0)

        return {
            "platform": "polymarket",
            "external_id": condition_id,
            "slug": raw.get("slug"),
            "title": raw.get("question", ""),
            "description": raw.get("description", ""),
            "category": category,
            "yes_price": yes_price,
            "no_price": (1 - yes_price) if yes_price is not None else None,
            "volume_24h": Decimal(str(volume_24h)),
            "volume_total": Decimal(str(raw.get("volumeClob") or raw.get("volume") or 0)),
            "liquidity": Decimal(str(liquidity_val)),
            "trader_count": int(raw.get("uniqueTraders24hr") or 0),
            "closes_at": _parse_dt(raw.get("endDateIso")),
            "linked_tickers": CATEGORY_TO_TICKERS.get(category, []),
            "raw_data": raw,
        }
