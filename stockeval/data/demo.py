"""Deterministic synthetic data so the app runs offline (demos, tests, CI).

Every number produced here is SIMULATED. The generator is seeded by the ticker,
so the same symbol always yields the same data.
"""

from __future__ import annotations

import zlib
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

from stockeval import config
from stockeval.data import macro_live
from stockeval.models import CompanyProfile, MacroContext, Metrics, NewsItem, Statements, StockData

# sector -> (pe range, roe range, net-margin range, dividend-yield range, annual drift range)
SECTOR_RANGES = {
    "Technology": ((18, 45), (0.12, 0.40), (0.10, 0.30), (0.0, 0.015), (0.05, 0.25)),
    "Financial Services": ((7, 15), (0.08, 0.20), (0.15, 0.30), (0.02, 0.08), (0.02, 0.12)),
    "Utilities": ((10, 20), (0.07, 0.14), (0.08, 0.18), (0.035, 0.09), (0.0, 0.08)),
    "Energy": ((5, 14), (0.08, 0.25), (0.06, 0.18), (0.03, 0.12), (-0.03, 0.12)),
    "Basic Materials": ((6, 18), (0.05, 0.22), (0.05, 0.20), (0.02, 0.09), (-0.05, 0.12)),
    "Consumer Defensive": ((15, 28), (0.12, 0.35), (0.05, 0.20), (0.02, 0.05), (0.02, 0.10)),
    "Consumer Cyclical": ((12, 40), (0.05, 0.25), (0.02, 0.12), (0.0, 0.03), (-0.05, 0.20)),
    "Healthcare": ((12, 30), (0.08, 0.30), (0.08, 0.25), (0.01, 0.04), (0.0, 0.12)),
    "Industrials": ((12, 28), (0.10, 0.25), (0.06, 0.15), (0.01, 0.03), (0.02, 0.14)),
    "Communication Services": ((10, 30), (0.06, 0.25), (0.06, 0.25), (0.0, 0.07), (-0.02, 0.15)),
    "Real Estate": ((15, 40), (0.03, 0.10), (0.15, 0.40), (0.04, 0.07), (-0.02, 0.08)),
}

HEADLINES = {
    1: [
        "{name} beats quarterly earnings estimates and raises full-year guidance",
        "Analysts upgrade {name} citing strong demand and margin expansion",
        "{name} announces share buyback program and dividend increase",
        "{name} wins major multi-year contract, shares rally",
        "{name} reports record revenue as growth accelerates",
    ],
    0: [
        "{name} to present at industry conference next month",
        "{name} appoints new board member",
        "What to watch in {name}'s upcoming quarterly report",
        "{name} shares trade flat as market awaits central bank decision",
    ],
    -1: [
        "{name} misses earnings expectations, cuts outlook",
        "Regulators open investigation into {name} business practices",
        "{name} downgraded by analysts on slowing growth",
        "{name} faces lawsuit over product recall",
        "{name} shares tumble after weak guidance",
    ],
}


def _rng(ticker: str, salt: str = "") -> np.random.Generator:
    return np.random.default_rng(zlib.crc32(f"{ticker}{salt}".encode()))


def _u(rng: np.random.Generator, bounds: tuple[float, float]) -> float:
    return float(rng.uniform(*bounds))


class DemoProvider:
    name = "Demo (synthetic data)"

    def __init__(self, end: datetime | None = None):
        self.end = pd.Timestamp(end or datetime.now()).normalize()

    def _identity(self, ticker: str) -> tuple[str, str, str]:
        entry = config.lookup(ticker)
        if entry:
            return entry
        rng = _rng(ticker, "id")
        return ticker.upper(), str(rng.choice(config.SECTORS)), config.country_for_ticker(ticker)

    def get_stock(self, ticker: str) -> StockData:
        name, sector, country = self._identity(ticker)
        rng = _rng(ticker)
        pe_r, roe_r, margin_r, dy_r, drift_r = SECTOR_RANGES.get(sector, SECTOR_RANGES["Industrials"])
        currency = config.COUNTRIES.get(country, config.COUNTRIES["United States"]).currency

        # --- prices: GBM with regime noise, 5 years of business days
        days = 5 * 252
        index = pd.bdate_range(end=self.end, periods=days)
        drift = _u(rng, drift_r)
        vol = _u(rng, (0.18, 0.45))
        shocks = rng.normal(drift / 252 - vol**2 / 504, vol / np.sqrt(252), days)
        start_price = _u(rng, (10, 300))
        close = start_price * np.exp(np.cumsum(shocks))
        spread = np.abs(rng.normal(0, vol / np.sqrt(252) / 2, days))
        open_ = close * np.exp(rng.normal(0, vol / np.sqrt(252) / 3, days))
        prices = pd.DataFrame(
            {
                "Open": open_,
                "High": np.maximum(open_, close) * (1 + spread),
                "Low": np.minimum(open_, close) * (1 - spread),
                "Close": close,
                "Volume": rng.lognormal(14, 0.4, days).round(),
            },
            index=index,
        )
        price = float(close[-1])

        # --- fundamentals
        pe = _u(rng, pe_r)
        if rng.random() < 0.08:
            pe = -_u(rng, (5, 30))  # occasional loss-maker
        eps = price / pe
        roe = _u(rng, roe_r)
        bvps = abs(eps) / roe
        shares = _u(rng, (2e8, 5e9))
        net_margin = _u(rng, margin_r)
        net_income = eps * shares
        revenue = abs(net_income) / net_margin
        dy = _u(rng, dy_r) if rng.random() > 0.15 else 0.0
        payout = min(1.2, dy * pe) if pe > 0 else None
        debt = _u(rng, (0.1, 2.0)) * bvps * shares

        metrics = Metrics(
            price=price,
            market_cap=price * shares,
            revenue=revenue,
            net_income=net_income,
            eps_ttm=eps,
            eps_forward=eps * (1 + _u(rng, (-0.1, 0.2))),
            book_value_per_share=bvps,
            pe=pe,
            forward_pe=pe / (1 + _u(rng, (-0.1, 0.2))) if pe > 0 else None,
            pb=price / bvps,
            peg=pe / max(1.0, _u(rng, (2, 25))) if pe > 0 else None,
            ps=price * shares / revenue,
            ev_ebitda=pe * _u(rng, (0.5, 0.8)) if pe > 0 else None,
            roe=roe if pe > 0 else -roe,
            roa=roe * _u(rng, (0.2, 0.6)) if pe > 0 else -roe * 0.3,
            gross_margin=min(0.9, net_margin + _u(rng, (0.1, 0.4))),
            operating_margin=net_margin * _u(rng, (1.2, 1.6)),
            net_margin=net_margin if pe > 0 else -net_margin,
            debt_to_equity=debt / (bvps * shares),
            current_ratio=_u(rng, (0.8, 3.0)),
            quick_ratio=_u(rng, (0.5, 2.0)),
            revenue_growth=_u(rng, (-0.08, 0.25)),
            earnings_growth=_u(rng, (-0.25, 0.35)),
            free_cash_flow=net_income * _u(rng, (0.6, 1.3)),
            operating_cash_flow=net_income * _u(rng, (1.1, 1.8)),
            total_debt=debt,
            total_cash=debt * _u(rng, (0.1, 1.2)),
            shares_outstanding=shares,
            beta=_u(rng, (0.5, 1.6)),
            dividend_rate=dy * price,
            dividend_yield=dy,
            payout_ratio=payout,
            five_year_avg_dividend_yield=dy * _u(rng, (0.7, 1.3)) if dy else None,
            high_52w=float(prices["High"].iloc[-252:].max()),
            low_52w=float(prices["Low"].iloc[-252:].min()),
            target_mean_price=price * (1 + _u(rng, (-0.1, 0.3))),
            recommendation_mean=_u(rng, (1.5, 3.5)),
        )

        # --- four years of annual statements, newest first
        growth = _u(rng, (-0.05, 0.15))
        years = [self.end.year - 1 - i for i in range(4)]
        factor = [(1 + growth) ** -i * (1 + rng.normal(0, 0.05)) for i in range(4)]
        total_assets = revenue / _u(rng, (0.3, 1.2))
        items = {
            "revenue": [revenue * f for f in factor],
            "gross_profit": [revenue * f * (metrics.gross_margin + rng.normal(0, 0.01)) for f in factor],
            "ebit": [net_income * 1.35 * f for f in factor],
            "net_income": [net_income * f for f in factor],
            "eps": [eps * f for f in factor],
            "total_assets": [total_assets * (1 + growth / 2) ** -i for i in range(4)],
            "total_liabilities": [total_assets * 0.55 * (1 + rng.normal(0, 0.03)) for _ in range(4)],
            "current_assets": [total_assets * 0.3 * (1 + rng.normal(0, 0.05)) for _ in range(4)],
            "current_liabilities": [total_assets * 0.3 / metrics.current_ratio * (1 + rng.normal(0, 0.05)) for _ in range(4)],
            "long_term_debt": [debt * (1 + rng.normal(0, 0.05)) for _ in range(4)],
            "retained_earnings": [total_assets * 0.2 * (1 + growth) ** -i for i in range(4)],
            "equity": [bvps * shares * (1 + growth) ** -i for i in range(4)],
            "shares": [shares * (1 + rng.normal(0, 0.01)) for _ in range(4)],
            "operating_cash_flow": [metrics.operating_cash_flow * f for f in factor],
            "free_cash_flow": [metrics.free_cash_flow * f for f in factor],
        }
        statements = Statements(years=years, items=items)

        # --- dividends: quarterly, growing, starting a random number of years back
        dividends = pd.Series(dtype=float)
        if dy:
            history_years = int(rng.integers(3, 25))
            div_growth = _u(rng, (-0.02, 0.08))
            dates = pd.date_range(end=self.end, periods=history_years * 4, freq="QS-FEB")
            annual_now = dy * price
            amounts = [annual_now / 4 / (1 + div_growth) ** ((len(dates) - 1 - i) / 4) for i in range(len(dates))]
            dividends = pd.Series(amounts, index=dates)

        profile = CompanyProfile(
            ticker=ticker,
            name=name,
            country=country,
            sector=sector,
            industry=sector,
            currency=currency,
            financial_currency=currency,
            exchange="DEMO",
            summary=f"{name} — synthetic demo profile. All figures are simulated.",
        )
        return StockData(profile, metrics, statements, prices, dividends, is_synthetic=True)

    def get_market_caps(self, tickers: list[str]) -> dict[str, float]:
        """Offline mode ranks by the reference market caps."""
        return {t: config.MARKET_CAP_REFERENCE[t] for t in tickers if t in config.MARKET_CAP_REFERENCE}

    def get_news(self, ticker: str, company_name: str, limit: int = 25) -> list[NewsItem]:
        rng = _rng(ticker, "news")
        bias = rng.normal(0, 0.5)
        now = datetime.now(timezone.utc)
        items = []
        for i in range(int(rng.integers(6, 14))):
            tone = int(np.clip(np.round(rng.normal(bias, 0.8)), -1, 1))
            template = HEADLINES[tone][int(rng.integers(0, len(HEADLINES[tone])))]
            items.append(
                NewsItem(
                    title=template.format(name=company_name),
                    publisher="Demo Newswire",
                    url="",
                    published=now - timedelta(days=float(rng.uniform(0, 30)), hours=i),
                    summary="Synthetic headline generated for demo mode.",
                    source="Demo",
                )
            )
        return sorted(items, key=lambda n: n.published, reverse=True)[:limit]

    def get_macro(self, country: str, overrides: dict | None = None) -> MacroContext:
        cfg = config.COUNTRIES.get(country, config.COUNTRIES["United States"])
        rates = macro_live.resolve(cfg.name, None, overrides)  # reference values only: no network
        rng = _rng(cfg.benchmark, "macro")
        index = pd.bdate_range(end=self.end, periods=2 * 252)
        bench = pd.Series(1000 * np.exp(np.cumsum(rng.normal(0.0003, 0.011, len(index)))), index=index)
        usd_rates = {"USD": 1.0, "BRL": 0.18, "GBP": 1.33, "EUR": 1.16, "JPY": 0.0066, "CAD": 0.72}
        return MacroContext(
            country=cfg.name,
            currency=cfg.currency,
            policy_rate=rates.values["policy_rate"],
            long_term_yield=rates.values["long_term_yield"],
            inflation=rates.values["inflation"],
            usd_per_local=usd_rates.get(cfg.currency, 1.0),
            fx_change_6m=float(rng.normal(0, 0.05)),
            benchmark=cfg.benchmark,
            benchmark_prices=bench,
            sources=rates.sources,
            as_of=rates.as_of,
        )
