"""Core data structures shared by data providers and analysis modules."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum

import pandas as pd


class Objective(str, Enum):
    """Investment objective that drives how component scores are weighted."""

    SHORT_TERM = "short_term"
    LONG_TERM = "long_term"
    DIVIDENDS = "dividends"
    CHART = "chart"

    @property
    def label(self) -> str:
        return {
            Objective.SHORT_TERM: "Short-term trading",
            Objective.LONG_TERM: "Long-term value investing",
            Objective.DIVIDENDS: "Dividend income",
            Objective.CHART: "Chart-based growth potential",
        }[self]


@dataclass
class CompanyProfile:
    ticker: str
    name: str
    country: str
    sector: str
    industry: str = ""
    currency: str = "USD"
    financial_currency: str = "USD"
    exchange: str = ""
    summary: str = ""
    # Multiply a financial-currency amount by this to express it in the trading currency.
    fin_to_trade_fx: float = 1.0


@dataclass
class Metrics:
    """Point-in-time fundamentals. All ratios are fractions (0.15 == 15%)."""

    price: float | None = None
    market_cap: float | None = None
    revenue: float | None = None
    net_income: float | None = None
    eps_ttm: float | None = None
    eps_forward: float | None = None
    book_value_per_share: float | None = None
    pe: float | None = None
    forward_pe: float | None = None
    pb: float | None = None
    peg: float | None = None
    ps: float | None = None
    ev_ebitda: float | None = None
    roe: float | None = None
    roa: float | None = None
    gross_margin: float | None = None
    operating_margin: float | None = None
    net_margin: float | None = None
    debt_to_equity: float | None = None
    current_ratio: float | None = None
    quick_ratio: float | None = None
    revenue_growth: float | None = None
    earnings_growth: float | None = None
    free_cash_flow: float | None = None
    operating_cash_flow: float | None = None
    total_debt: float | None = None
    total_cash: float | None = None
    shares_outstanding: float | None = None
    beta: float | None = None
    dividend_rate: float | None = None
    dividend_yield: float | None = None
    payout_ratio: float | None = None
    five_year_avg_dividend_yield: float | None = None
    high_52w: float | None = None
    low_52w: float | None = None
    target_mean_price: float | None = None
    recommendation_mean: float | None = None

    @property
    def earnings_yield(self) -> float | None:
        if self.pe and self.pe > 0:
            return 1.0 / self.pe
        return None

    @property
    def fcf_yield(self) -> float | None:
        if self.free_cash_flow is not None and self.market_cap:
            return self.free_cash_flow / self.market_cap
        return None


# Normalized keys for annual statements (values newest first).
STATEMENT_KEYS = (
    "revenue",
    "gross_profit",
    "ebit",
    "net_income",
    "eps",
    "total_assets",
    "total_liabilities",
    "current_assets",
    "current_liabilities",
    "long_term_debt",
    "retained_earnings",
    "equity",
    "shares",
    "operating_cash_flow",
    "free_cash_flow",
)


@dataclass
class Statements:
    """Annual financial statements, each series ordered newest first."""

    years: list[int] = field(default_factory=list)
    items: dict[str, list[float | None]] = field(default_factory=dict)

    def series(self, key: str) -> list[float | None]:
        return self.items.get(key, [])

    def value(self, key: str, index: int = 0) -> float | None:
        values = self.series(key)
        if index < len(values):
            return values[index]
        return None

    def __len__(self) -> int:
        return len(self.years)


@dataclass
class NewsItem:
    title: str
    publisher: str
    url: str
    published: datetime | None
    summary: str = ""
    source: str = ""


@dataclass
class StockData:
    profile: CompanyProfile
    metrics: Metrics
    statements: Statements
    prices: pd.DataFrame  # columns: Open, High, Low, Close, Volume; DatetimeIndex
    dividends: pd.Series  # per-share cash dividends indexed by ex-date
    is_synthetic: bool = False

    @property
    def ticker(self) -> str:
        return self.profile.ticker


@dataclass
class MacroContext:
    country: str
    currency: str
    policy_rate: float  # fraction
    long_term_yield: float  # fraction, 10-year government bond
    inflation: float  # fraction, year over year
    usd_per_local: float | None = None
    fx_change_6m: float | None = None  # > 0 means the local currency depreciated vs USD
    benchmark: str = ""
    benchmark_prices: pd.Series | None = None
    sources: dict[str, str] = field(default_factory=dict)  # field -> where the value came from
    as_of: dict[str, date] = field(default_factory=dict)  # field -> observation date

    @property
    def rates_source(self) -> str:
        kinds = {"live" if not s.startswith(("Reference", "User")) else s.split(" ")[0].lower() for s in self.sources.values()}
        return " + ".join(sorted(kinds)) or "reference"

    @property
    def real_rate(self) -> float:
        return self.policy_rate - self.inflation
