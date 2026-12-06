"""Scoring primitives shared by every analysis module.

Every module returns a :class:`ComponentScore` made of :class:`Signal` objects.
Each signal is scored 0-100 (or ``None`` when data is missing); the component
score is the weighted mean of the available signals.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field


@dataclass
class Signal:
    name: str
    value: str
    score: float | None
    comment: str = ""
    weight: float = 1.0

    @property
    def available(self) -> bool:
        return self.score is not None


@dataclass
class ComponentScore:
    key: str
    name: str
    signals: list[Signal] = field(default_factory=list)
    summary: str = ""
    details: dict = field(default_factory=dict)

    @property
    def score(self) -> float | None:
        available = [s for s in self.signals if s.available and s.weight > 0]
        if not available:
            return None
        total_weight = sum(s.weight for s in available)
        return sum(s.score * s.weight for s in available) / total_weight

    @property
    def coverage(self) -> float:
        """Share of signal weight that had data (0-1)."""
        total = sum(s.weight for s in self.signals)
        if not total:
            return 0.0
        return sum(s.weight for s in self.signals if s.available) / total


def is_number(value) -> bool:
    return value is not None and isinstance(value, (int, float)) and math.isfinite(value)


def clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, value))


def linear_score(value: float | None, worst: float, best: float) -> float | None:
    """Map ``value`` linearly so that ``worst`` -> 0 and ``best`` -> 100 (clipped).

    Works in both directions: pass worst > best when lower values are better.
    """
    if not is_number(value) or worst == best:
        return None
    return clamp((value - worst) / (best - worst) * 100.0)


def band_score(value: float | None, ideal_low: float, ideal_high: float, tolerance: float) -> float | None:
    """100 inside [ideal_low, ideal_high], decaying linearly to 0 at ``tolerance`` outside."""
    if not is_number(value):
        return None
    if ideal_low <= value <= ideal_high:
        return 100.0
    distance = ideal_low - value if value < ideal_low else value - ideal_high
    return clamp(100.0 * (1 - distance / tolerance))


def pct(value: float | None, digits: int = 1) -> str:
    return f"{value * 100:.{digits}f}%" if is_number(value) else "n/a"


def num(value: float | None, digits: int = 2) -> str:
    if not is_number(value):
        return "n/a"
    magnitude = abs(value)
    for threshold, suffix in ((1e12, "T"), (1e9, "B"), (1e6, "M")):
        if magnitude >= threshold:
            return f"{value / threshold:.{digits}f}{suffix}"
    return f"{value:,.{digits}f}"


def verdict(score: float | None) -> str:
    if score is None:
        return "Insufficient data"
    if score >= 75:
        return "Strong fit"
    if score >= 60:
        return "Good fit"
    if score >= 45:
        return "Neutral"
    if score >= 30:
        return "Weak fit"
    return "Poor fit"
