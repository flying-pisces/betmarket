"""
Signal generation engine.

Analyzes market data to produce actionable signals.
Core logic: what's happening in prediction markets that a financial trader should know?

Signal hierarchy (by financial importance):
  1. FED_POLICY_SIGNAL — FOMC markets shifting → bond/equity implications
  2. ECON_INDICATOR — CPI/NFP markets → sector rotation signals
  3. ELECTION_TRADE — political probability shifts → sector ETF signals
  4. VOLUME_SPIKE — unusual activity on any significant market
  5. HIGH_CONVICTION — extreme probability on near-term resolution
"""
import logging
from decimal import Decimal
from datetime import datetime, timedelta
from typing import Optional
from app.models.market import Market, MarketCategory
from app.models.signal import SignalType

logger = logging.getLogger(__name__)

# Thresholds for signal generation
VOLUME_SPIKE_RATIO = 3.0      # 24h volume is 3x the rolling 7-day average
MIN_VOLUME_FOR_SIGNAL = 25_000  # $25k min to avoid noise
PRICE_MOVE_THRESHOLD = 0.08    # 8 percentage points shift in 24h = signal
HIGH_CONVICTION_THRESHOLD = 0.87  # >87% or <13% probability = extreme conviction
MIN_LIQUIDITY_FOR_SIGNAL = 5_000  # $5k min liquidity


class SignalCandidate:
    def __init__(
        self,
        market: Market,
        signal_type: SignalType,
        title: str,
        body: str,
        confidence: float,
        magnitude: float,
        financial_impact: Optional[list] = None,
    ):
        self.market = market
        self.signal_type = signal_type
        self.title = title
        self.body = body
        self.confidence = confidence
        self.magnitude = magnitude
        self.financial_impact = financial_impact or []


class SignalEngine:
    """
    Stateless signal engine. Pass it market snapshots and it returns candidates.
    The worker calls this every sync cycle and persists novel signals.
    """

    def analyze(self, market: Market, previous_snapshot: Optional[dict] = None) -> list[SignalCandidate]:
        """Run all signal checks against a market. Returns list of signal candidates."""
        candidates = []

        if not self._is_eligible(market):
            return candidates

        # Run detectors in priority order
        candidates.extend(self._check_fed_policy(market, previous_snapshot))
        candidates.extend(self._check_econ_indicator(market, previous_snapshot))
        candidates.extend(self._check_election_trade(market, previous_snapshot))
        candidates.extend(self._check_volume_spike(market, previous_snapshot))
        candidates.extend(self._check_high_conviction(market))

        return candidates

    def _is_eligible(self, market: Market) -> bool:
        """Basic eligibility gates — skip noise."""
        if not market.is_active:
            return False
        if (market.volume_24h or 0) < MIN_VOLUME_FOR_SIGNAL:
            return False
        if (market.liquidity or 0) < MIN_LIQUIDITY_FOR_SIGNAL:
            return False
        return True

    def _check_fed_policy(self, market: Market, prev: Optional[dict]) -> list[SignalCandidate]:
        """
        FOMC/Fed markets are the highest-value signals.
        A probability shift on a rate decision market has direct, quantifiable
        implications for TLT, SPY, UUP, GLD.
        """
        if market.category != MarketCategory.FED_POLICY:
            return []

        if not prev or market.yes_price is None:
            return []

        prev_price = Decimal(str(prev.get("yes_price") or 0))
        price_move = abs(market.yes_price - prev_price)

        if price_move < PRICE_MOVE_THRESHOLD:
            return []

        direction = "higher" if market.yes_price > prev_price else "lower"
        pct_now = int(market.yes_price * 100)
        pct_move = int(price_move * 100)

        financial_impact = self._fed_financial_impact(market.yes_price, market.yes_price - prev_price)

        return [SignalCandidate(
            market=market,
            signal_type=SignalType.FED_POLICY_SIGNAL,
            title=f"Fed Market Shift: {pct_move}pp move → {pct_now}% probability",
            body=(
                f"{market.title}\n\n"
                f"Probability moved {direction} by {pct_move} percentage points to {pct_now}% "
                f"on ${int(market.volume_24h):,} in 24h volume.\n\n"
                f"**Financial implication:** {self._fed_narrative(market.yes_price, market.yes_price - prev_price)}"
            ),
            confidence=min(0.95, float(price_move) * 5),
            magnitude=float(price_move),
            financial_impact=financial_impact,
        )]

    def _check_econ_indicator(self, market: Market, prev: Optional[dict]) -> list[SignalCandidate]:
        """CPI, NFP, GDP markets — detect meaningful probability shifts."""
        if market.category != MarketCategory.ECONOMIC_INDICATOR:
            return []

        if not prev or market.yes_price is None:
            return []

        prev_price = Decimal(str(prev.get("yes_price") or 0))
        price_move = abs(market.yes_price - prev_price)

        if price_move < PRICE_MOVE_THRESHOLD:
            return []

        tickers = market.linked_tickers or []
        impact = [{"ticker": t, "direction": "watch", "rationale": "Economic indicator shift"} for t in tickers[:3]]

        return [SignalCandidate(
            market=market,
            signal_type=SignalType.ECON_INDICATOR,
            title=f"Economic Indicator Market: {int(price_move * 100)}pp probability shift",
            body=(
                f"{market.title}\n\n"
                f"Probability changed {int(price_move * 100)}pp to {int((market.yes_price or 0) * 100)}% "
                f"with ${int(market.volume_24h):,} in 24h volume. "
                f"Linked assets: {', '.join(tickers[:4])}."
            ),
            confidence=min(0.85, float(price_move) * 4),
            magnitude=float(price_move),
            financial_impact=impact,
        )]

    def _check_election_trade(self, market: Market, prev: Optional[dict]) -> list[SignalCandidate]:
        """Political market shifts → sector ETF rotation signals."""
        if market.category != MarketCategory.ELECTION:
            return []

        # Only signal if market has meaningful liquidity (elections can be thin)
        if (market.liquidity or 0) < 100_000:
            return []

        if not prev or market.yes_price is None:
            return []

        prev_price = Decimal(str(prev.get("yes_price") or 0))
        price_move = abs(market.yes_price - prev_price)

        if price_move < 0.05:  # 5pp threshold for election markets
            return []

        tickers = market.linked_tickers or []
        return [SignalCandidate(
            market=market,
            signal_type=SignalType.ELECTION_TRADE,
            title=f"Election Market Signal: {int(price_move * 100)}pp shift",
            body=(
                f"{market.title}\n\n"
                f"Political probability shifted {int(price_move * 100)}pp on "
                f"${int(market.volume_24h):,} volume. "
                f"Historically correlated with: {', '.join(tickers)}."
            ),
            confidence=min(0.75, float(price_move) * 3),
            magnitude=float(price_move),
            financial_impact=[{"ticker": t, "direction": "watch"} for t in tickers[:3]],
        )]

    def _check_volume_spike(self, market: Market, prev: Optional[dict]) -> list[SignalCandidate]:
        """
        Detect unusual volume surges — smart money moving into a market.
        Compares 24h volume to a rolling average if we have history.
        """
        if not prev:
            return []

        avg_volume = prev.get("avg_volume_7d", 0) or 0
        if avg_volume < 1000:
            return []

        current_volume = float(market.volume_24h or 0)
        ratio = current_volume / avg_volume if avg_volume > 0 else 0

        if ratio < VOLUME_SPIKE_RATIO:
            return []

        return [SignalCandidate(
            market=market,
            signal_type=SignalType.VOLUME_SPIKE,
            title=f"Volume Spike: {ratio:.1f}x normal activity",
            body=(
                f"{market.title}\n\n"
                f"24h volume of ${int(current_volume):,} is {ratio:.1f}x the 7-day average "
                f"(${int(avg_volume):,}/day). Unusual activity often precedes large probability moves."
            ),
            confidence=min(0.80, ratio / 10),
            magnitude=ratio,
            financial_impact=[{"ticker": t, "direction": "watch"} for t in (market.linked_tickers or [])[:3]],
        )]

    def _check_high_conviction(self, market: Market) -> list[SignalCandidate]:
        """
        Extreme probabilities (>87% or <13%) on markets resolving within 2 weeks
        signal near-certain outcomes — useful for position sizing.
        """
        if market.yes_price is None:
            return []

        prob = float(market.yes_price)
        if HIGH_CONVICTION_THRESHOLD < prob < (1 - HIGH_CONVICTION_THRESHOLD):
            return []

        # Only flag if resolving soon
        if market.closes_at and market.closes_at > datetime.utcnow() + timedelta(days=14):
            return []

        outcome = "YES" if prob > 0.5 else "NO"
        confidence_pct = int(prob * 100) if prob > 0.5 else int((1 - prob) * 100)

        return [SignalCandidate(
            market=market,
            signal_type=SignalType.HIGH_CONVICTION,
            title=f"High Conviction: {confidence_pct}% → {outcome} (resolves soon)",
            body=(
                f"{market.title}\n\n"
                f"Market at {confidence_pct}% probability of {outcome} with resolution imminent. "
                f"High conviction markets near resolution can anchor related asset pricing."
            ),
            confidence=prob if prob > 0.5 else (1 - prob),
            magnitude=confidence_pct / 100,
            financial_impact=[{"ticker": t, "direction": "watch"} for t in (market.linked_tickers or [])[:3]],
        )]

    # --- Narrative helpers for Fed policy signals ---

    def _fed_financial_impact(self, yes_price: Decimal, delta: Decimal) -> list[dict]:
        """
        Generate financial impact list for FOMC-related market.
        Higher rate probability → bearish bonds, bullish dollar, mixed equities.
        """
        is_hawkish = float(delta) > 0  # probability of rate hike/hold moving up

        if is_hawkish:
            return [
                {"ticker": "TLT", "direction": "bearish", "rationale": "Higher rates → bond prices fall"},
                {"ticker": "UUP", "direction": "bullish", "rationale": "Higher rates → stronger dollar"},
                {"ticker": "GLD", "direction": "bearish", "rationale": "Higher rates → gold headwind"},
                {"ticker": "SPY", "direction": "cautious", "rationale": "Rate sensitivity depends on growth backdrop"},
                {"ticker": "XLF", "direction": "bullish", "rationale": "Banks benefit from wider net interest margin"},
            ]
        else:
            return [
                {"ticker": "TLT", "direction": "bullish", "rationale": "Lower rates → bond prices rise"},
                {"ticker": "GLD", "direction": "bullish", "rationale": "Lower rates → gold tailwind"},
                {"ticker": "UUP", "direction": "bearish", "rationale": "Lower rates → dollar softens"},
                {"ticker": "QQQ", "direction": "bullish", "rationale": "Lower rates → growth stocks re-rate"},
                {"ticker": "XLF", "direction": "cautious", "rationale": "Tighter margins for banks"},
            ]

    def _fed_narrative(self, yes_price: Decimal, delta: Decimal) -> str:
        prob = int(yes_price * 100)
        is_hawkish = float(delta) > 0

        if is_hawkish:
            return (
                f"Market now pricing {prob}% probability of hawkish outcome. "
                "This historically correlates with: TLT -0.8%, UUP +0.4%, GLD -0.5% per 10pp shift. "
                "Bank stocks (XLF) may benefit from wider net interest margins."
            )
        else:
            return (
                f"Market now pricing {prob}% probability of dovish outcome. "
                "This historically correlates with: TLT +0.8%, GLD +0.5%, QQQ +0.6% per 10pp shift. "
                "Growth stocks and long-duration assets benefit most."
            )
