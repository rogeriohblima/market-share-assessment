"""Dividend income analysis.

Looks at yield (absolute and versus the risk-free rate), payout sustainability,
dividend growth and consistency, plus Décio Bazin's fair-price method:
fair price = average annual dividend per share / required yield (6% by default).
"""

from __future__ import annotations

import pandas as pd

from stockeval.analysis.base import ComponentScore, Signal, band_score, is_number, linear_score, num, pct
from stockeval.models import MacroContext, StockData

DEFAULT_BAZIN_YIELD = 0.06


def annual_dividends(dividends: pd.Series, include_current_year: bool = False) -> pd.Series:
    """Total dividends per calendar year (complete years only by default)."""
    if dividends is None or dividends.empty:
        return pd.Series(dtype=float)
    index = pd.DatetimeIndex(dividends.index)
    yearly = dividends.groupby(index.year).sum()
    if not include_current_year and len(yearly) > 1:
        yearly = yearly.iloc[:-1]
    return yearly.astype(float)


def trailing_dividends(dividends: pd.Series, as_of: pd.Timestamp | None = None) -> float:
    if dividends is None or dividends.empty:
        return 0.0
    index = pd.DatetimeIndex(dividends.index)
    if index.tz is not None:
        index = index.tz_localize(None)
    as_of = as_of or index.max()
    mask = index > as_of - pd.Timedelta(days=365)
    return float(dividends[mask].sum())


def dividend_cagr(yearly: pd.Series, years: int = 5) -> float | None:
    yearly = yearly[yearly > 0]
    if len(yearly) < 2:
        return None
    window = yearly.iloc[-(years + 1) :]
    start, end = window.iloc[0], window.iloc[-1]
    span = window.index[-1] - window.index[0]
    if start <= 0 or span <= 0:
        return None
    return (end / start) ** (1 / span) - 1


def consecutive_increases(yearly: pd.Series) -> int:
    count = 0
    values = list(yearly.values)
    for i in range(len(values) - 1, 0, -1):
        if values[i] >= values[i - 1] * 0.999 and values[i] > 0:
            count += 1
        else:
            break
    return count


def bazin_fair_price(yearly: pd.Series, required_yield: float = DEFAULT_BAZIN_YIELD, years: int = 5) -> float | None:
    recent = yearly.iloc[-years:]
    if recent.empty or recent.mean() <= 0 or required_yield <= 0:
        return None
    return float(recent.mean() / required_yield)


def analyze(stock: StockData, macro: MacroContext, required_yield: float = DEFAULT_BAZIN_YIELD) -> ComponentScore:
    m = stock.metrics
    yearly = annual_dividends(stock.dividends)
    dy = m.dividend_yield
    signals: list[Signal] = []

    if not dy:
        signals.append(Signal("Dividend yield", pct(dy), 0.0, "The company pays no regular dividend.", 3.0))
        return ComponentScore("dividends", "Dividends", signals, "No dividend income: unsuitable for an income objective.")

    signals.append(Signal("Dividend yield", pct(dy), linear_score(dy, 0.0, 0.08), "Cash return at today's price.", 2.0))

    spread = dy - macro.long_term_yield
    signals.append(
        Signal(
            "Yield spread vs 10y government bond",
            pct(spread),
            linear_score(spread, -0.06, 0.03),
            f"Local 10y yield is {pct(macro.long_term_yield)}; equities must compensate for extra risk.",
            1.5,
        )
    )

    payout = m.payout_ratio
    signals.append(
        Signal(
            "Payout ratio",
            pct(payout),
            band_score(payout, 0.25, 0.65, 0.45) if is_number(payout) and payout > 0 else None,
            "25-65% leaves room to keep paying through a bad year.",
            1.5,
        )
    )

    if is_number(m.free_cash_flow) and is_number(m.shares_outstanding) and m.shares_outstanding > 0 and is_number(m.price):
        dividends_paid = dy * m.price * m.shares_outstanding
        coverage = m.free_cash_flow / dividends_paid if dividends_paid else None
        signals.append(
            Signal(
                "Free-cash-flow coverage",
                f"{num(coverage)}x",
                linear_score(coverage, 0.5, 2.0),
                "Dividends funded by cash flow, not debt.",
                1.25,
            )
        )

    cagr = dividend_cagr(yearly)
    signals.append(Signal("Dividend growth (5y CAGR)", pct(cagr), linear_score(cagr, -0.05, 0.10), weight=1.25))

    paid_years = int((yearly > 0).sum())
    signals.append(Signal("Years paying dividends", str(paid_years), linear_score(paid_years, 0, 15)))

    streak = consecutive_increases(yearly)
    signals.append(Signal("Consecutive years without a cut", str(streak), linear_score(streak, 0, 10), weight=0.75))

    if is_number(m.five_year_avg_dividend_yield) and m.five_year_avg_dividend_yield > 0:
        rel = dy / m.five_year_avg_dividend_yield - 1
        signals.append(
            Signal(
                "Yield vs 5y average",
                pct(rel),
                linear_score(rel, -0.3, 0.3),
                "Yield above its own history suggests the stock is cheap relative to its payout.",
                0.75,
            )
        )

    fair = bazin_fair_price(yearly, required_yield)
    upside = fair / m.price - 1 if fair and is_number(m.price) and m.price > 0 else None
    signals.append(
        Signal(
            f"Bazin fair price (required yield {pct(required_yield, 0)})",
            f"{num(fair)} ({pct(upside)} vs price)",
            linear_score(upside, -0.4, 0.3),
            "Décio Bazin: buy only when the average dividend implies the required yield.",
            1.25,
        )
    )

    score = ComponentScore("dividends", "Dividends", signals)
    score.summary = (
        f"Yield {pct(dy)} ({pct(spread)} over the 10y bond), payout {pct(payout)}, "
        f"{paid_years} years of payments, Bazin fair price {num(fair)}."
    )
    score.details = {"annual": yearly, "bazin_fair_price": fair}
    return score
