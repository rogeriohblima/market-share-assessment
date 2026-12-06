"""Relative valuation and quality versus same-sector competitors."""

from __future__ import annotations

import pandas as pd

from stockeval.analysis.base import ComponentScore, Signal, is_number, num, pct
from stockeval.models import StockData

# metric attribute, label, higher_is_better, formatter
PEER_METRICS = (
    ("pe", "P/E", False, num),
    ("pb", "P/B", False, num),
    ("ev_ebitda", "EV/EBITDA", False, num),
    ("roe", "ROE", True, pct),
    ("net_margin", "Net margin", True, pct),
    ("revenue_growth", "Revenue growth", True, pct),
    ("debt_to_equity", "Debt/Equity", False, num),
    ("dividend_yield", "Dividend yield", True, pct),
)

# Multiples where negative values are meaningless (losses) and must be excluded.
POSITIVE_ONLY = {"pe", "pb", "ev_ebitda"}


def peer_table(stock: StockData, peers: list[StockData]) -> pd.DataFrame:
    rows = []
    for s in [stock, *peers]:
        row = {"Ticker": s.ticker, "Company": s.profile.name, "Country": s.profile.country}
        for attr, label, _hib, _fmt in PEER_METRICS:
            row[label] = getattr(s.metrics, attr)
        rows.append(row)
    return pd.DataFrame(rows)


def _percentile(value: float, others: list[float], higher_is_better: bool) -> float:
    """Share of the group (including the stock) the value beats, 0-100."""
    group = others + [value]
    if higher_is_better:
        beaten = sum(v < value for v in group) + 0.5 * (sum(v == value for v in group) - 1)
    else:
        beaten = sum(v > value for v in group) + 0.5 * (sum(v == value for v in group) - 1)
    return 100.0 * beaten / (len(group) - 1)


def analyze(stock: StockData, peers: list[StockData]) -> ComponentScore:
    signals: list[Signal] = []
    if not peers:
        return ComponentScore(
            "peers", "Peer comparison", [Signal("Competitors", "none found", None)], "No competitors available for comparison."
        )

    for attr, label, higher_is_better, fmt in PEER_METRICS:
        value = getattr(stock.metrics, attr)
        others = [getattr(p.metrics, attr) for p in peers]
        others = [v for v in others if is_number(v)]
        if attr in POSITIVE_ONLY:
            others = [v for v in others if v > 0]
        if not is_number(value) or len(others) < 2:
            signals.append(Signal(f"{label} vs peers", fmt(value), None))
            continue
        if attr in POSITIVE_ONLY and value <= 0:
            signals.append(Signal(f"{label} vs peers", fmt(value), 0.0, "Negative multiple: the company is loss-making."))
            continue
        if attr == "dividend_yield" and not value and not any(others):
            continue
        median = float(pd.Series(others).median())
        score = _percentile(value, others, higher_is_better)
        signals.append(Signal(f"{label} vs peers", f"{fmt(value)} (median {fmt(median)})", score))

    score = ComponentScore("peers", "Peer comparison", signals)
    names = ", ".join(p.ticker for p in peers)
    best = [s.name.replace(" vs peers", "") for s in signals if s.available and s.score >= 70]
    worst = [s.name.replace(" vs peers", "") for s in signals if s.available and s.score <= 30]
    score.summary = f"Compared with {names}."
    if best:
        score.summary += " Leads on " + ", ".join(best) + "."
    if worst:
        score.summary += " Lags on " + ", ".join(worst) + "."
    score.details = {"table": peer_table(stock, peers)}
    return score
