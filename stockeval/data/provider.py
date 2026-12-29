"""Data-provider interface."""

from __future__ import annotations

from typing import Protocol

from stockeval.models import MacroContext, NewsItem, StockData


class DataError(RuntimeError):
    """Raised when data for a ticker cannot be retrieved."""


class DataProvider(Protocol):
    name: str

    def get_stock(self, ticker: str) -> StockData: ...

    def get_news(self, ticker: str, company_name: str, limit: int = 25) -> list[NewsItem]: ...

    def get_macro(self, country: str, overrides: dict | None = None) -> MacroContext: ...

    def get_market_caps(self, tickers: list[str]) -> dict[str, float]:
        """Market caps in USD billions; missing tickers fall back to config.MARKET_CAP_REFERENCE."""
        ...
