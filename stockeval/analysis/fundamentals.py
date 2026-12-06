"""Classic fundamental analysis: quality, financial health, growth, valuation.

Includes two well-known academic scores computed from annual statements:
* Piotroski F-Score (2000) — nine binary tests of profitability, leverage and efficiency.
* Altman Z-Score (1968) — bankruptcy-risk model for non-financial companies.
"""

from __future__ import annotations

from dataclasses import dataclass

from stockeval.analysis.base import ComponentScore, Signal, is_number, linear_score, num, pct
from stockeval.config import FINANCIAL_SECTORS
from stockeval.models import Statements, StockData


@dataclass
class PiotroskiResult:
    score: int
    tests: dict[str, bool | None]

    @property
    def evaluated(self) -> int:
        return sum(v is not None for v in self.tests.values())


def _div(a: float | None, b: float | None) -> float | None:
    if is_number(a) and is_number(b) and b != 0:
        return a / b
    return None


def _gt(a: float | None, b: float | None) -> bool | None:
    if is_number(a) and is_number(b):
        return a > b
    return None


def piotroski(statements: Statements) -> PiotroskiResult | None:
    if len(statements) < 2:
        return None
    s = statements
    ni0, ni1 = s.value("net_income", 0), s.value("net_income", 1)
    ta0, ta1 = s.value("total_assets", 0), s.value("total_assets", 1)
    cfo0 = s.value("operating_cash_flow", 0)
    roa0, roa1 = _div(ni0, ta0), _div(ni1, ta1)
    lev0 = _div(s.value("long_term_debt", 0), ta0)
    lev1 = _div(s.value("long_term_debt", 1), ta1)
    cr0 = _div(s.value("current_assets", 0), s.value("current_liabilities", 0))
    cr1 = _div(s.value("current_assets", 1), s.value("current_liabilities", 1))
    sh0, sh1 = s.value("shares", 0), s.value("shares", 1)
    gm0 = _div(s.value("gross_profit", 0), s.value("revenue", 0))
    gm1 = _div(s.value("gross_profit", 1), s.value("revenue", 1))
    at0 = _div(s.value("revenue", 0), ta0)
    at1 = _div(s.value("revenue", 1), ta1)

    tests = {
        "Positive net income": ni0 > 0 if is_number(ni0) else None,
        "Positive operating cash flow": cfo0 > 0 if is_number(cfo0) else None,
        "Improving ROA": _gt(roa0, roa1),
        "Cash flow exceeds net income (accrual quality)": _gt(cfo0, ni0),
        "Lower long-term leverage": _gt(lev1, lev0) if lev0 is not None and lev1 is not None else None,
        "Improving current ratio": _gt(cr0, cr1),
        "No share dilution": (sh0 <= sh1) if is_number(sh0) and is_number(sh1) else None,
        "Improving gross margin": _gt(gm0, gm1),
        "Improving asset turnover": _gt(at0, at1),
    }
    # Zero long-term debt in both years counts as "not increasing leverage".
    if lev0 == 0 and lev1 == 0:
        tests["Lower long-term leverage"] = True
    return PiotroskiResult(sum(bool(v) for v in tests.values()), tests)


def altman_z(stock: StockData) -> float | None:
    """Original Altman Z-Score for public non-financial companies."""
    if stock.profile.sector in FINANCIAL_SECTORS:
        return None
    s = stock.statements
    ta = s.value("total_assets")
    tl = s.value("total_liabilities")
    if not (is_number(ta) and ta > 0 and is_number(tl) and tl > 0):
        return None
    wc = None
    if is_number(s.value("current_assets")) and is_number(s.value("current_liabilities")):
        wc = s.value("current_assets") - s.value("current_liabilities")
    re = s.value("retained_earnings")
    ebit = s.value("ebit")
    sales = s.value("revenue")
    market_cap = stock.metrics.market_cap
    if not all(is_number(x) for x in (wc, re, ebit, sales, market_cap)):
        return None
    # Market cap is in the trading currency; statements are in the financial currency.
    market_cap_fin = market_cap / (stock.profile.fin_to_trade_fx or 1.0)
    return 1.2 * wc / ta + 1.4 * re / ta + 3.3 * ebit / ta + 0.6 * market_cap_fin / tl + 1.0 * sales / ta


def analyze(stock: StockData) -> ComponentScore:
    m = stock.metrics
    is_financial = stock.profile.sector in FINANCIAL_SECTORS
    signals: list[Signal] = []

    # --- Quality / profitability
    signals.append(
        Signal(
            "Return on equity", pct(m.roe), linear_score(m.roe, 0.0, 0.20), "Buffett/Graham favourite: ≥ 15% is excellent.", 1.5
        )
    )
    signals.append(Signal("Return on assets", pct(m.roa), linear_score(m.roa, 0.0, 0.10 if not is_financial else 0.015)))
    signals.append(Signal("Net margin", pct(m.net_margin), linear_score(m.net_margin, 0.0, 0.20)))
    if not is_financial:
        signals.append(Signal("Operating margin", pct(m.operating_margin), linear_score(m.operating_margin, 0.0, 0.25)))

    # --- Financial health
    if not is_financial:
        signals.append(
            Signal(
                "Debt to equity",
                num(m.debt_to_equity),
                linear_score(m.debt_to_equity, 2.5, 0.3),
                "Lower leverage means more resilience.",
                1.25,
            )
        )
        signals.append(Signal("Current ratio", num(m.current_ratio), linear_score(m.current_ratio, 0.7, 2.0)))
        net_cash = None
        if is_number(m.total_cash) and is_number(m.total_debt):
            net_cash = m.total_cash - m.total_debt
        signals.append(
            Signal(
                "Net cash (debt)",
                num(net_cash),
                None if net_cash is None or not m.market_cap else linear_score(net_cash / m.market_cap, -0.5, 0.1),
                weight=0.5,
            )
        )

    # --- Cash generation
    signals.append(
        Signal(
            "Free-cash-flow yield",
            pct(m.fcf_yield),
            linear_score(m.fcf_yield, -0.02, 0.08),
            "Owner earnings relative to price.",
            1.25,
        )
    )

    # --- Growth
    signals.append(Signal("Revenue growth (YoY)", pct(m.revenue_growth), linear_score(m.revenue_growth, -0.10, 0.15)))
    signals.append(Signal("Earnings growth (YoY)", pct(m.earnings_growth), linear_score(m.earnings_growth, -0.20, 0.20)))

    # --- Valuation
    pe_score = None
    if is_number(m.pe):
        pe_score = 0.0 if m.pe <= 0 else linear_score(m.pe, 40, 10)
    signals.append(Signal("P/E", num(m.pe), pe_score, weight=1.25))
    signals.append(
        Signal(
            "Forward P/E",
            num(m.forward_pe),
            linear_score(m.forward_pe, 35, 10) if is_number(m.forward_pe) and m.forward_pe > 0 else None,
        )
    )
    if not is_financial:
        signals.append(
            Signal(
                "EV / EBITDA",
                num(m.ev_ebitda),
                linear_score(m.ev_ebitda, 25, 6) if is_number(m.ev_ebitda) and m.ev_ebitda > 0 else None,
            )
        )
    signals.append(
        Signal(
            "PEG ratio",
            num(m.peg),
            linear_score(m.peg, 3.0, 0.8) if is_number(m.peg) and m.peg > 0 else None,
            "Lynch: PEG below 1 suggests growth at a reasonable price.",
            0.75,
        )
    )

    # --- Composite academic scores
    f = piotroski(stock.statements)
    if f and f.evaluated >= 5:
        normalized = f.score / f.evaluated * 9
        signals.append(
            Signal(
                "Piotroski F-Score",
                f"{f.score}/{f.evaluated} tests",
                linear_score(normalized, 2, 8),
                "8-9 strong, 0-2 weak (Piotroski, 2000).",
                1.5,
            )
        )
    z = altman_z(stock)
    if z is not None:
        zone = "safe" if z > 2.99 else "grey" if z > 1.81 else "distress"
        signals.append(
            Signal(
                "Altman Z-Score",
                f"{z:.2f} ({zone} zone)",
                linear_score(z, 1.2, 3.5),
                "Bankruptcy-risk model (Altman, 1968).",
                1.25,
            )
        )

    if is_number(m.target_mean_price) and is_number(m.price) and m.price > 0:
        upside = m.target_mean_price / m.price - 1
        signals.append(
            Signal("Analyst target upside", pct(upside), linear_score(upside, -0.15, 0.30), "Consensus mean target price.", 0.5)
        )

    score = ComponentScore("fundamentals", "Fundamentals", signals)
    strengths = [s.name for s in signals if s.available and s.score >= 75]
    weaknesses = [s.name for s in signals if s.available and s.score <= 25]
    parts = []
    if strengths:
        parts.append("Strengths: " + ", ".join(strengths[:4]) + ".")
    if weaknesses:
        parts.append("Weaknesses: " + ", ".join(weaknesses[:4]) + ".")
    score.summary = " ".join(parts) or "Fundamentals are broadly average."
    score.details = {"piotroski": f, "altman_z": z}
    return score
