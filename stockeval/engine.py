"""Orchestrates data retrieval and every analysis module for a list of tickers."""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from stockeval import config
from stockeval.analysis import dividends, fundamentals, graham, macro, news, peers, technical
from stockeval.analysis.base import ComponentScore
from stockeval.analysis.scoring import ScoreCard, combine
from stockeval.data.provider import DataError, DataProvider
from stockeval.models import MacroContext, NewsItem, Objective, StockData

log = logging.getLogger(__name__)


@dataclass
class AnalysisSettings:
    objective: Objective = Objective.LONG_TERM
    weights: dict[str, float] | None = None
    macro_overrides: dict[str, dict] = field(default_factory=dict)  # country -> overrides
    bazin_yield: float = dividends.DEFAULT_BAZIN_YIELD
    peer_count: int = 5
    include_news: bool = True


@dataclass
class StockAnalysis:
    stock: StockData
    macro: MacroContext
    peers: list[StockData]
    news: list[NewsItem]
    components: dict[str, ComponentScore]
    card: ScoreCard


def analyze_stock(
    stock: StockData,
    macro_ctx: MacroContext,
    peer_data: list[StockData],
    news_items: list[NewsItem],
    settings: AnalysisSettings,
) -> StockAnalysis:
    components = {
        "fundamentals": fundamentals.analyze(stock),
        "graham": graham.analyze(stock, macro_ctx),
        "dividends": dividends.analyze(stock, macro_ctx, settings.bazin_yield),
        "technical": technical.analyze_momentum(stock.prices, macro_ctx.benchmark_prices),
        "growth": technical.analyze_growth(stock.prices),
        "peers": peers.analyze(stock, peer_data),
        "macro": macro.analyze(stock, macro_ctx),
        "news": news.analyze(news_items),
    }
    card = combine(stock.ticker, stock.profile.name, settings.objective, components, settings.weights)
    return StockAnalysis(stock, macro_ctx, peer_data, news_items, components, card)


class Engine:
    def __init__(self, provider: DataProvider, max_workers: int = 6):
        self.provider = provider
        self.max_workers = max_workers
        self._stocks: dict[str, StockData | DataError] = {}
        self._macro: dict[tuple, MacroContext] = {}

    def stock(self, ticker: str) -> StockData:
        if ticker not in self._stocks:
            try:
                self._stocks[ticker] = self.provider.get_stock(ticker)
            except DataError as exc:
                self._stocks[ticker] = exc
            except Exception as exc:  # noqa: BLE001 - provider bugs/network issues
                self._stocks[ticker] = DataError(f"{ticker}: {exc}")
        result = self._stocks[ticker]
        if isinstance(result, DataError):
            raise result
        return result

    def macro(self, country: str, overrides: dict | None = None) -> MacroContext:
        key = (country, tuple(sorted((overrides or {}).items())))
        if key not in self._macro:
            self._macro[key] = self.provider.get_macro(country, overrides)
        return self._macro[key]

    def _safe_stocks(self, tickers: list[str]) -> list[StockData]:
        with ThreadPoolExecutor(self.max_workers) as pool:
            results = list(pool.map(self._try_stock, tickers))
        return [r for r in results if r is not None]

    def _try_stock(self, ticker: str) -> StockData | None:
        try:
            return self.stock(ticker)
        except DataError as exc:
            log.warning("%s", exc)
            return None

    def analyze(self, tickers: list[str], settings: AnalysisSettings) -> tuple[list[StockAnalysis], list[str]]:
        """Return analyses (sorted by overall score) and a list of error messages."""
        errors: list[str] = []
        stocks = []
        tickers = list(dict.fromkeys(config.normalize_ticker(t) for t in tickers))
        for data in self._fetch_many(tickers):
            if isinstance(data, DataError):
                errors.append(str(data))
            else:
                stocks.append(data)

        results = []
        for stock in stocks:
            country = stock.profile.country
            macro_ctx = self.macro(country, settings.macro_overrides.get(country))
            peer_tickers = config.peers_for(stock.ticker, stock.profile.sector, country, settings.peer_count)
            peer_data = self._safe_stocks(peer_tickers) if peer_tickers else []
            news_items: list[NewsItem] = []
            if settings.include_news:
                try:
                    news_items = self.provider.get_news(stock.ticker, stock.profile.name)
                except Exception as exc:  # noqa: BLE001
                    errors.append(f"News for {stock.ticker} unavailable: {exc}")
            results.append(analyze_stock(stock, macro_ctx, peer_data, news_items, settings))

        results.sort(key=lambda a: a.card.overall if a.card.overall is not None else -1, reverse=True)
        return results, errors

    def _fetch_many(self, tickers: list[str]) -> list[StockData | DataError]:
        def fetch(ticker: str) -> StockData | DataError:
            try:
                return self.stock(ticker)
            except DataError as exc:
                return exc

        with ThreadPoolExecutor(self.max_workers) as pool:
            return list(pool.map(fetch, tickers))
