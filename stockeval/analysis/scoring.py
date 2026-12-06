"""Objective-driven aggregation of component scores into one 0-100 score."""

from __future__ import annotations

from dataclasses import dataclass, field

from stockeval.analysis.base import ComponentScore, verdict
from stockeval.models import Objective

COMPONENTS = ("fundamentals", "graham", "dividends", "technical", "growth", "peers", "macro", "news")

COMPONENT_LABELS = {
    "fundamentals": "Fundamentals",
    "graham": "Graham value",
    "dividends": "Dividends",
    "technical": "Technical momentum",
    "growth": "Growth potential",
    "peers": "Peer comparison",
    "macro": "Macro environment",
    "news": "News sentiment",
}

# Weights per objective (each row sums to 100).
PROFILES: dict[Objective, dict[str, float]] = {
    Objective.SHORT_TERM: {
        "technical": 35,
        "news": 20,
        "macro": 15,
        "growth": 10,
        "peers": 10,
        "fundamentals": 10,
        "graham": 0,
        "dividends": 0,
    },
    Objective.LONG_TERM: {
        "fundamentals": 25,
        "graham": 20,
        "growth": 15,
        "peers": 10,
        "macro": 10,
        "news": 10,
        "dividends": 5,
        "technical": 5,
    },
    Objective.DIVIDENDS: {
        "dividends": 40,
        "fundamentals": 20,
        "graham": 10,
        "macro": 10,
        "peers": 5,
        "growth": 5,
        "technical": 5,
        "news": 5,
    },
    Objective.CHART: {
        "growth": 55,
        "technical": 45,
        "fundamentals": 0,
        "graham": 0,
        "dividends": 0,
        "peers": 0,
        "macro": 0,
        "news": 0,
    },
}


@dataclass
class ScoreCard:
    ticker: str
    name: str
    objective: Objective
    components: dict[str, ComponentScore]
    weights: dict[str, float]
    overall: float | None = None
    contributions: dict[str, float] = field(default_factory=dict)
    effective_weights: dict[str, float] = field(default_factory=dict)

    @property
    def verdict(self) -> str:
        return verdict(self.overall)

    @property
    def confidence(self) -> float:
        """Weighted data coverage across the components that count for this objective."""
        total = sum(self.weights.get(k, 0) for k in self.components)
        if not total:
            return 0.0
        return sum(self.weights.get(k, 0) * c.coverage for k, c in self.components.items()) / total


def combine(
    ticker: str,
    name: str,
    objective: Objective,
    components: dict[str, ComponentScore],
    weights: dict[str, float] | None = None,
) -> ScoreCard:
    """Weighted mean of available components; missing components' weight is redistributed."""
    weights = dict(weights or PROFILES[objective])
    available = {k: c.score for k, c in components.items() if c.score is not None and weights.get(k, 0) > 0}
    total = sum(weights[k] for k in available)
    card = ScoreCard(ticker, name, objective, components, weights)
    if total > 0:
        card.effective_weights = {k: weights[k] / total for k in available}
        card.contributions = {k: available[k] * card.effective_weights[k] for k in available}
        card.overall = sum(card.contributions.values())
    return card
