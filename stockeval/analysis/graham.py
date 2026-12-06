"""Benjamin Graham's defensive-investor framework (The Intelligent Investor, ch. 14).

Implements:
* The seven defensive-investor criteria, adapted to data that is freely available.
* The Graham Number: sqrt(22.5 * EPS * BVPS).
* The revised Graham intrinsic-value formula: V = EPS * (8.5 + 2g) * 4.4 / Y.
* Margin of safety against both estimates.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import pandas as pd

from stockeval.analysis.base import ComponentScore, Signal, is_number, linear_score, num, pct
from stockeval.config import FINANCIAL_SECTORS
from stockeval.models import MacroContext, StockData

MIN_MARKET_CAP_USD = 2e9  # Graham's "adequate size", inflation-adjusted
MAX_PE = 15.0
MAX_PB = 1.5
MAX_PE_X_PB = 22.5
MAX_GROWTH = 0.15  # cap for the growth term of the formula


@dataclass
class GrahamValuation:
    graham_number: float | None
    intrinsic_value: float | None
    growth_used: float | None
    bond_yield_used: float
    margin_of_safety_number: float | None
    margin_of_safety_formula: float | None


def graham_number(eps: float | None, bvps: float | None) -> float | None:
    if not (is_number(eps) and is_number(bvps)) or eps <= 0 or bvps <= 0:
        return None
    return math.sqrt(22.5 * eps * bvps)


def graham_formula_value(eps: float | None, growth: float | None, bond_yield: float) -> float | None:
    """Revised Graham formula. ``growth`` and ``bond_yield`` are fractions.

    4.4 was the AAA corporate yield in 1962; the ratio 4.4/Y re-bases the
    multiple to the current long-term yield.
    """
    if not is_number(eps) or eps <= 0 or bond_yield <= 0:
        return None
    g = max(0.0, min(MAX_GROWTH, growth if is_number(growth) else 0.0)) * 100
    return eps * (8.5 + 2 * g) * 4.4 / (bond_yield * 100)


def _margin(value: float | None, price: float | None) -> float | None:
    if is_number(value) and is_number(price) and price > 0:
        return (value - price) / price
    return None


def _estimated_growth(stock: StockData) -> float | None:
    """Prefer historical EPS CAGR from statements; fall back to reported earnings growth."""
    eps = [e for e in stock.statements.series("eps") if is_number(e)]
    if len(eps) >= 3 and eps[-1] > 0 and eps[0] > 0:
        years = len(eps) - 1
        return (eps[0] / eps[-1]) ** (1 / years) - 1
    return stock.metrics.earnings_growth


def valuation(stock: StockData, macro: MacroContext) -> GrahamValuation:
    m = stock.metrics
    growth = _estimated_growth(stock)
    # Graham used AAA corporate bonds; we use the 10y sovereign yield plus a 1pp credit spread.
    bond_yield = max(0.01, macro.long_term_yield + 0.01)
    number = graham_number(m.eps_ttm, m.book_value_per_share)
    formula = graham_formula_value(m.eps_ttm, growth, bond_yield)
    return GrahamValuation(
        graham_number=number,
        intrinsic_value=formula,
        growth_used=growth,
        bond_yield_used=bond_yield,
        margin_of_safety_number=_margin(number, m.price),
        margin_of_safety_formula=_margin(formula, m.price),
    )


def _dividend_years(dividends: pd.Series) -> int:
    """Number of consecutive calendar years, ending last year, with a dividend paid."""
    if dividends is None or dividends.empty:
        return 0
    years = set(pd.DatetimeIndex(dividends.index).year)
    current = max(years)
    # The current year may be incomplete; start counting from the latest year with payments.
    count = 0
    while current in years:
        count += 1
        current -= 1
    return count


def analyze(stock: StockData, macro: MacroContext) -> ComponentScore:
    m = stock.metrics
    is_financial = stock.profile.sector in FINANCIAL_SECTORS
    signals: list[Signal] = []
    passed: dict[str, bool | None] = {}

    # 1. Adequate size
    cap_usd = m.market_cap * macro.usd_per_local if is_number(m.market_cap) and macro.usd_per_local else None
    ok = cap_usd >= MIN_MARKET_CAP_USD if cap_usd is not None else None
    passed["Adequate size"] = ok
    signals.append(
        Signal(
            "Adequate size (market cap ≥ USD 2B)",
            f"USD {num(cap_usd)}",
            None if ok is None else (100.0 if ok else 20.0),
            "Large companies are more resilient to downturns.",
            weight=0.5,
        )
    )

    # 2. Strong financial condition
    if is_financial:
        passed["Strong financial condition"] = None
        signals.append(
            Signal(
                "Strong financial condition",
                "n/a for financials",
                None,
                "Current-ratio tests do not apply to banks and insurers.",
            )
        )
    else:
        cr_ok = m.current_ratio >= 2 if is_number(m.current_ratio) else None
        de_ok = m.debt_to_equity <= 1 if is_number(m.debt_to_equity) else None
        checks = [c for c in (cr_ok, de_ok) if c is not None]
        ok = all(checks) if checks else None
        passed["Strong financial condition"] = ok
        parts = [s for s in (linear_score(m.current_ratio, 0.8, 2.0), linear_score(m.debt_to_equity, 2.0, 0.5)) if s is not None]
        partial = sum(parts) / len(parts) if parts else None
        signals.append(
            Signal(
                "Strong financial condition (current ratio ≥ 2, D/E ≤ 1)",
                f"CR {num(m.current_ratio)} · D/E {num(m.debt_to_equity)}",
                partial,
                "Graham required current assets of at least twice current liabilities.",
            )
        )

    # 3. Earnings stability
    net_income = [v for v in stock.statements.series("net_income") if is_number(v)]
    if net_income:
        positive = sum(v > 0 for v in net_income)
        ok = positive == len(net_income)
        passed["Earnings stability"] = ok
        signals.append(
            Signal(
                "Earnings stability (no losses)",
                f"{positive}/{len(net_income)} profitable years",
                100.0 * positive / len(net_income),
                "Graham asked for positive earnings in each of the past 10 years; free data covers fewer years.",
            )
        )
    else:
        passed["Earnings stability"] = None
        signals.append(Signal("Earnings stability (no losses)", "n/a", None))

    # 4. Dividend record
    years = _dividend_years(stock.dividends)
    ok = years >= 20 if years else False
    passed["Dividend record"] = ok
    signals.append(
        Signal(
            "Dividend record (20 years uninterrupted)",
            f"{years} consecutive years",
            linear_score(years, 0, 20),
            "Uninterrupted dividends signal durable earning power.",
            weight=0.75,
        )
    )

    # 5. Earnings growth (Graham: +33% over 10 years ≈ 2.9% a year)
    growth = _estimated_growth(stock)
    ok = growth >= 0.029 if is_number(growth) else None
    passed["Earnings growth"] = ok
    signals.append(
        Signal(
            "Earnings growth (≥ 2.9% a year)",
            pct(growth),
            linear_score(growth, -0.05, 0.06),
            "Equivalent to Graham's one-third growth over ten years.",
        )
    )

    # 6. Moderate P/E
    ok = 0 < m.pe <= MAX_PE if is_number(m.pe) else None
    passed["Moderate P/E"] = ok
    pe_score = None
    if is_number(m.pe):
        pe_score = 0.0 if m.pe <= 0 else linear_score(m.pe, 30, MAX_PE)
    signals.append(Signal("Moderate P/E (≤ 15)", num(m.pe), pe_score, "Price no more than 15x average earnings.", weight=1.25))

    # 7. Moderate price to assets
    product = m.pe * m.pb if is_number(m.pe) and is_number(m.pb) and m.pe > 0 else None
    ok = None
    if is_number(m.pb):
        ok = m.pb <= MAX_PB or (product is not None and product <= MAX_PE_X_PB)
    passed["Moderate P/B"] = ok
    pb_score = None
    if product is not None:
        pb_score = linear_score(product, 50, MAX_PE_X_PB)
    elif is_number(m.pb):
        pb_score = linear_score(m.pb, 4, MAX_PB)
    signals.append(
        Signal(
            "Moderate P/B (≤ 1.5 or P/E × P/B ≤ 22.5)",
            f"P/B {num(m.pb)} · P/E×P/B {num(product)}",
            pb_score,
            "Avoid paying much more than the net assets behind each share.",
            weight=1.25,
        )
    )

    # Margin of safety
    val = valuation(stock, macro)
    mos = val.margin_of_safety_number
    signals.append(
        Signal(
            "Margin of safety vs Graham Number",
            pct(mos),
            linear_score(mos, -0.5, 0.33),
            f"Graham Number {num(val.graham_number)} vs price {num(m.price)}.",
            weight=1.5,
        )
    )
    signals.append(
        Signal(
            "Margin of safety vs Graham formula",
            pct(val.margin_of_safety_formula),
            linear_score(val.margin_of_safety_formula, -0.5, 0.33),
            f"V = EPS × (8.5 + 2g) × 4.4 / Y with g = {pct(val.growth_used)}, Y = {pct(val.bond_yield_used)}.",
        )
    )

    known = [v for v in passed.values() if v is not None]
    criteria_met = sum(known)
    summary = (
        f"Meets {criteria_met} of {len(known)} applicable defensive-investor criteria. "
        f"Graham Number {num(val.graham_number)}, formula value {num(val.intrinsic_value)}."
    )
    return ComponentScore(
        "graham",
        "Graham value",
        signals,
        summary,
        details={"criteria": passed, "valuation": val},
    )
