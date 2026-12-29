"""News sentiment and market-impact analysis.

Each headline (plus summary) is scored with VADER, extended with a finance
lexicon, then weighted by:
* event category — earnings, M&A, legal, guidance, ratings... carry different market impact;
* recency — exponential decay with a 7-day half-life.
The aggregate becomes a 0-100 score (50 = neutral news flow).
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from datetime import datetime, timezone

from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

from stockeval.analysis.base import ComponentScore, Signal, clamp, linear_score
from stockeval.models import NewsItem

HALF_LIFE_DAYS = 7.0

# Additions to VADER's general-purpose lexicon (scale roughly -4..+4).
FINANCE_LEXICON = {
    "beat": 2.0,
    "beats": 2.0,
    "outperform": 2.0,
    "outperforms": 2.0,
    "upgrade": 2.5,
    "upgraded": 2.5,
    "upgrades": 2.5,
    "raises": 1.5,
    "raised": 1.5,
    "record": 1.5,
    "surge": 2.5,
    "surges": 2.5,
    "soar": 2.5,
    "soars": 2.5,
    "rally": 2.0,
    "rallies": 2.0,
    "jump": 1.5,
    "jumps": 1.5,
    "gain": 1.2,
    "gains": 1.2,
    "profit": 1.2,
    "profitable": 1.5,
    "buyback": 1.5,
    "repurchase": 1.2,
    "dividend": 0.8,
    "growth": 1.0,
    "expands": 1.0,
    "approval": 1.8,
    "approved": 1.8,
    "wins": 1.8,
    "contract": 0.8,
    "bullish": 2.5,
    "miss": -2.0,
    "misses": -2.0,
    "missed": -2.0,
    "downgrade": -2.5,
    "downgraded": -2.5,
    "downgrades": -2.5,
    "underperform": -2.0,
    "cut": -1.5,
    "cuts": -1.5,
    "slash": -2.0,
    "slashes": -2.0,
    "plunge": -2.8,
    "plunges": -2.8,
    "tumble": -2.5,
    "tumbles": -2.5,
    "slump": -2.2,
    "slumps": -2.2,
    "fall": -1.2,
    "falls": -1.2,
    "drop": -1.3,
    "drops": -1.3,
    "loss": -1.8,
    "losses": -1.8,
    "lawsuit": -2.0,
    "sued": -2.0,
    "probe": -1.8,
    "investigation": -1.8,
    "fraud": -3.2,
    "bankruptcy": -3.5,
    "default": -2.8,
    "recall": -2.0,
    "layoffs": -1.5,
    "fine": -1.5,
    "fined": -1.8,
    "penalty": -1.8,
    "warning": -1.5,
    "bearish": -2.5,
    "delay": -1.2,
    "delays": -1.2,
    "halt": -1.8,
    "scandal": -3.0,
    "resigns": -1.2,
    "strike": -1.2,
    "shortfall": -2.0,
    "writedown": -2.2,
    "impairment": -2.0,
    "volatile": -0.8,
    "dilution": -1.8,
    "sanctions": -1.8,
    "tariff": -1.2,
    "tariffs": -1.2,
    # Price-move verbs VADER treats as neutral.
    "dropped": -1.5,
    "fell": -1.5,
    "slumped": -2.0,
    "plunged": -2.5,
    "tumbled": -2.2,
    "sank": -1.8,
    "sinks": -1.8,
    "slid": -1.4,
    "slides": -1.4,
    "jumped": 1.6,
    "soared": 2.2,
    "surged": 2.2,
    "rallied": 1.8,
    "climbed": 1.4,
    "climbs": 1.4,
    "rose": 1.2,
    "gained": 1.4,
    "upside": 1.8,
    "downside": -1.8,
    "overweight": 1.5,
    "underweight": -1.5,
    "avoid": -1.5,
}

# Finance phrases whose meaning differs from their words ("price target cut ... 72% upside",
# "cuts costs", "rate cut"). Each match adds a fixed score and is removed from the text
# before VADER runs, so the individual words are not counted twice.
_PCT = r"(\d+(?:\.\d+)?)\s*%"
PHRASE_RULES: tuple[tuple[re.Pattern[str], float | None], ...] = tuple(
    (re.compile(pattern, re.IGNORECASE), score)
    for pattern, score in (
        # None = proportional to the percentage (see _phrase_score).
        (rf"{_PCT}\s+(?:potential\s+)?upside", None),
        (rf"{_PCT}\s+(?:potential\s+)?downside", None),
        (
            r"(?:cuts?|lower(?:s|ed)?|slash(?:es|ed)?|reduc(?:es|ed)|trims?|trimmed)\s+(?:its\s+|their\s+)?"
            r"(?:full[- ]year\s+|annual\s+|fy\s*\d*\s+)?(?:outlook|guidance|forecasts?|targets?)",
            -0.6,
        ),
        (r"(?:outlook|guidance|forecast)\s+(?:cut|lowered|slashed|reduced)", -0.6),
        (
            r"(?:raises?|raised|lifts?|lifted|boosts?|boosted|hikes?|hiked)\s+(?:its\s+|their\s+)?"
            r"(?:full[- ]year\s+|annual\s+|fy\s*\d*\s+)?(?:outlook|guidance|forecasts?)",
            0.6,
        ),
        (r"price\s+target\s+(?:is\s+)?(?:cut|lowered|reduced|trimmed|slashed)", -0.3),
        (r"(?:cuts?|lower(?:s|ed)?|trims?|trimmed|reduc(?:es|ed))\s+(?:the\s+|its\s+)?price\s+target", -0.3),
        (r"price\s+target\s+(?:is\s+)?(?:raised|increased|lifted|hiked|boosted)", 0.35),
        (r"(?:raises?|raised|lifts?|lifted|boosts?|boosted|hikes?|hiked)\s+(?:the\s+|its\s+)?price\s+target", 0.35),
        (r"(?:cuts?|slash(?:es|ed)?|suspends?|suspended|eliminates?)\s+(?:its\s+|the\s+)?(?:quarterly\s+)?dividend", -0.6),
        (r"dividend\s+(?:cut|suspension|suspended|slashed)", -0.6),
        (
            r"(?:raises?|raised|hikes?|hiked|boosts?|boosted|increases?|increased)\s+(?:its\s+|the\s+)?(?:quarterly\s+)?dividend",
            0.5,
        ),
        (r"(?:cuts?|cutting|slash(?:es|ed|ing)?|reduc(?:es|ed|ing))\s+(?:its\s+)?costs?", 0.3),
        (r"cost[- ]cut(?:s|ting)?", 0.3),
        (r"(?:interest[- ])?rate[- ]cuts?", 0.1),
        (r"tax[- ]cuts?", 0.2),
        (r"(?:job|workforce|staff)\s+cuts?|layoffs?|lays\s+off", -0.25),
        (r"(?:stock|shares?)\s+(?:is\s+|are\s+)?(?:down|lower)\b", -0.4),
        (r"(?:stock|shares?)\s+(?:is\s+|are\s+)?(?:up|higher)\b", 0.4),
    )
)

# category -> (keywords, impact multiplier)
CATEGORIES: dict[str, tuple[tuple[str, ...], float]] = {
    "Earnings": (("earnings", "quarter", "results", "revenue", "profit", "eps", "q1", "q2", "q3", "q4"), 1.5),
    "Guidance": (("guidance", "outlook", "forecast", "expects", "raises", "cuts"), 1.6),
    "M&A": (("acquire", "acquisition", "merger", "takeover", "deal", "buyout", "stake"), 1.4),
    "Legal & regulatory": (
        ("lawsuit", "probe", "investigation", "regulator", "antitrust", "fine", "sec ", "court", "settlement"),
        1.4,
    ),
    "Analyst rating": (("upgrade", "downgrade", "price target", "rating", "analyst", "overweight", "underweight"), 1.2),
    "Capital return": (("dividend", "buyback", "repurchase", "payout"), 1.1),
    "Management": (("ceo", "cfo", "chief executive", "resigns", "appoints", "board"), 1.1),
    "Product & operations": (("launch", "product", "contract", "plant", "production", "recall", "approval"), 1.0),
    "Macro & market": (("rates", "inflation", "fed", "central bank", "tariff", "economy", "market"), 0.8),
}


@dataclass
class ScoredNews:
    item: NewsItem
    sentiment: float  # -1..1
    category: str
    impact: float  # signed, already includes category and recency weights
    weight: float

    @property
    def label(self) -> str:
        if self.sentiment >= 0.25:
            return "Positive"
        if self.sentiment <= -0.25:
            return "Negative"
        return "Neutral"

    @property
    def impact_level(self) -> str:
        magnitude = abs(self.sentiment) * CATEGORIES.get(self.category, ((), 1.0))[1]
        if magnitude >= 0.9:
            return "High"
        if magnitude >= 0.4:
            return "Medium"
        return "Low"


_analyzer: SentimentIntensityAnalyzer | None = None


def analyzer() -> SentimentIntensityAnalyzer:
    global _analyzer
    if _analyzer is None:
        _analyzer = SentimentIntensityAnalyzer()
        _analyzer.lexicon.update(FINANCE_LEXICON)
    return _analyzer


def classify(text: str) -> str:
    lowered = f" {text.lower()} "
    best, hits = "General", 0
    for category, (keywords, _mult) in CATEGORIES.items():
        # Prefix match so "downgrade" also matches "downgraded" and "analyst" matches "analysts".
        count = sum(1 for k in keywords if re.search(rf"\b{re.escape(k.strip())}", lowered))
        if count > hits:
            best, hits = category, count
    return best


def _phrase_score(match: re.Match[str], score: float | None) -> float:
    if score is not None:
        return score
    pct = float(match.group(1))
    sign = -1.0 if "downside" in match.group(0).lower() else 1.0
    return sign * min(0.6, 0.15 + pct / 100)


def phrase_adjustment(text: str) -> tuple[float, str]:
    """Return (sum of phrase-rule scores, text with matched phrases removed)."""
    total = 0.0
    for pattern, score in PHRASE_RULES:
        for match in pattern.finditer(text):
            total += _phrase_score(match, score)
        text = pattern.sub(" ", text)
    return total, text


def sentiment(text: str) -> float:
    adjustment, rest = phrase_adjustment(text)
    base = float(analyzer().polarity_scores(rest)["compound"]) if rest.strip() else 0.0
    return clamp(base + adjustment, -1.0, 1.0)


def _age_days(published: datetime | None, now: datetime) -> float:
    if published is None:
        return 14.0
    if published.tzinfo is None:
        published = published.replace(tzinfo=timezone.utc)
    return max(0.0, (now - published).total_seconds() / 86400)


def score_items(items: list[NewsItem], now: datetime | None = None) -> list[ScoredNews]:
    now = now or datetime.now(timezone.utc)
    scored = []
    for item in items:
        # Headlines carry most of the signal; summaries add context at half weight.
        head = sentiment(item.title)
        body = sentiment(item.summary) if item.summary else head
        s = 0.7 * head + 0.3 * body
        category = classify(f"{item.title} {item.summary}")
        multiplier = CATEGORIES.get(category, ((), 1.0))[1]
        recency = math.pow(0.5, _age_days(item.published, now) / HALF_LIFE_DAYS)
        weight = multiplier * recency
        scored.append(ScoredNews(item, s, category, s * weight, weight))
    return sorted(scored, key=lambda n: n.item.published or datetime.min.replace(tzinfo=timezone.utc), reverse=True)


def analyze(items: list[NewsItem], now: datetime | None = None) -> ComponentScore:
    scored = score_items(items, now)
    if not scored:
        return ComponentScore(
            "news", "News sentiment", [Signal("Recent news", "none found", None)], "No recent news found.", {"items": []}
        )

    total_weight = sum(n.weight for n in scored)
    weighted = sum(n.impact for n in scored) / total_weight if total_weight else 0.0
    positives = sum(n.label == "Positive" for n in scored)
    negatives = sum(n.label == "Negative" for n in scored)
    high_impact_negative = [n for n in scored if n.label == "Negative" and n.impact_level == "High"]

    signals = [
        Signal(
            "Weighted news sentiment",
            f"{weighted:+.2f}",
            clamp(50 + 60 * weighted),
            "VADER + finance lexicon, weighted by recency and event type.",
            2.0,
        ),
        Signal(
            "Positive vs negative headlines",
            f"{positives} positive / {negatives} negative of {len(scored)}",
            linear_score((positives - negatives) / len(scored), -0.6, 0.6),
        ),
        Signal(
            "High-impact negative events",
            str(len(high_impact_negative)),
            linear_score(len(high_impact_negative), 3, 0),
            "Lawsuits, guidance cuts, downgrades and similar events.",
        ),
    ]
    # Low news coverage means low confidence: pull the score towards neutral.
    confidence = min(1.0, len(scored) / 8)
    for s in signals:
        s.score = 50 + (s.score - 50) * confidence

    tone = "positive" if weighted > 0.1 else "negative" if weighted < -0.1 else "neutral"
    score = ComponentScore("news", "News sentiment", signals)
    score.summary = f"{len(scored)} articles analyzed; overall tone is {tone} ({weighted:+.2f})."
    score.details = {"items": scored, "weighted": weighted}
    return score
