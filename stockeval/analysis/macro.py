"""Macro-economic context: interest rates, currency, market regime.

The scores are heuristics built on well-established relationships:
* High real interest rates compress valuation multiples, hurting long-duration
  and leveraged sectors (tech, real estate, utilities) and helping banks' margins.
* A weakening local currency helps exporters and commodity producers paid in USD,
  and hurts importers and companies with foreign-currency debt.
* The "Fed model": an equity's earnings yield should exceed the bond yield.
* A benchmark above its 200-day average signals a supportive market regime.
"""

from __future__ import annotations

from stockeval.analysis.base import ComponentScore, Signal, clamp, is_number, linear_score, pct
from stockeval.analysis.technical import period_return, sma
from stockeval.config import DEFAULT_TRAITS, SECTOR_TRAITS
from stockeval.models import MacroContext, StockData

NEUTRAL_REAL_RATE = 0.015


def analyze(stock: StockData, macro: MacroContext) -> ComponentScore:
    traits = SECTOR_TRAITS.get(stock.profile.sector, DEFAULT_TRAITS)
    signals: list[Signal] = []

    # Interest-rate regime: positive tightness = restrictive policy.
    tightness = macro.real_rate - NEUTRAL_REAL_RATE
    rate_effect = clamp(traits.rate * tightness / 0.06, -1, 1)  # ±6pp of tightness saturates
    signals.append(
        Signal(
            "Interest-rate environment",
            f"Policy {pct(macro.policy_rate, 2)}, real {pct(macro.real_rate)}",
            50 + 50 * rate_effect,
            f"{stock.profile.sector} rate sensitivity {traits.rate:+.1f}; "
            f"{'restrictive' if tightness > 0 else 'accommodative'} real rates "
            f"({pct(tightness)} vs neutral).",
            1.5,
        )
    )

    # Earnings yield vs bond yield (equity risk premium).
    ey = stock.metrics.earnings_yield
    erp = ey - macro.long_term_yield if ey is not None else None
    signals.append(
        Signal(
            "Earnings yield vs 10y bond (equity risk premium)",
            f"{pct(ey)} vs {pct(macro.long_term_yield)}",
            linear_score(erp, -0.05, 0.04),
            "Graham: a stock's earnings yield should beat high-grade bonds.",
            1.5,
        )
    )

    # Currency
    if is_number(macro.fx_change_6m) and macro.currency != "USD":
        fx_effect = clamp(traits.fx * macro.fx_change_6m / 0.10, -1, 1)  # ±10% saturates
        direction = "weakened" if macro.fx_change_6m > 0 else "strengthened"
        signals.append(
            Signal(
                "Currency trend (6 months vs USD)",
                f"{macro.currency} {direction} {pct(abs(macro.fx_change_6m))}",
                50 + 50 * fx_effect,
                f"{stock.profile.sector} FX sensitivity {traits.fx:+.1f} (exporters gain from a weaker currency).",
            )
        )
    elif is_number(macro.fx_change_6m):
        # For USD stocks fx_change_6m holds the dollar index change, sign-flipped.
        fx_effect = clamp(traits.fx * macro.fx_change_6m / 0.10, -1, 1)
        signals.append(
            Signal(
                "US dollar trend (6 months, DXY)",
                f"USD {'weakened' if macro.fx_change_6m > 0 else 'strengthened'} {pct(abs(macro.fx_change_6m))}",
                50 + 50 * fx_effect,
                "A weaker dollar helps US exporters' foreign earnings.",
                0.75,
            )
        )

    # Market regime
    bench = macro.benchmark_prices
    if bench is not None and len(bench.dropna()) > 200:
        bench = bench.dropna()
        above = float(bench.iloc[-1] / sma(bench, 200).iloc[-1] - 1)
        ret6m = period_return(bench, 126)
        regime = linear_score(above, -0.10, 0.10)
        # Cyclical sectors feel the market regime more.
        regime_score = 50 + (regime - 50) * (0.5 + 0.5 * traits.cyclical)
        signals.append(
            Signal(
                f"Market regime ({macro.benchmark})",
                f"{pct(above)} vs 200-day average, 6m {pct(ret6m)}",
                regime_score,
                "Bull markets lift most stocks; cyclicals amplify the effect.",
            )
        )

    # Inflation
    inflation_score = linear_score(macro.inflation, 0.10, 0.02)
    signals.append(
        Signal(
            "Inflation", pct(macro.inflation), inflation_score, "High inflation erodes real returns and pressures margins.", 0.5
        )
    )

    score = ComponentScore("macro", "Macro environment", signals)
    score.summary = (
        f"{macro.country}: policy rate {pct(macro.policy_rate, 2)}, 10y {pct(macro.long_term_yield)}, "
        f"inflation {pct(macro.inflation)} ({macro.rates_source} data)."
    )
    return score
