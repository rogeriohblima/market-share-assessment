"""Live market data from Yahoo Finance (via yfinance) and Google News RSS."""

from __future__ import annotations

import logging
import math
import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import quote_plus

import pandas as pd

from stockeval import config
from stockeval.data import macro_live
from stockeval.data.provider import DataError
from stockeval.models import CompanyProfile, MacroContext, Metrics, NewsItem, Statements, StockData

log = logging.getLogger(__name__)

# normalized key -> candidate row labels in yfinance statements
STATEMENT_ROWS = {
    "revenue": ("Total Revenue", "Operating Revenue"),
    "gross_profit": ("Gross Profit",),
    "ebit": ("EBIT", "Operating Income"),
    "net_income": ("Net Income", "Net Income Common Stockholders"),
    "eps": ("Diluted EPS", "Basic EPS"),
    "total_assets": ("Total Assets",),
    "total_liabilities": ("Total Liabilities Net Minority Interest", "Total Liabilities"),
    "current_assets": ("Current Assets",),
    "current_liabilities": ("Current Liabilities",),
    "long_term_debt": ("Long Term Debt", "Long Term Debt And Capital Lease Obligation"),
    "retained_earnings": ("Retained Earnings",),
    "equity": ("Stockholders Equity", "Common Stock Equity"),
    "shares": ("Ordinary Shares Number", "Share Issued"),
    "operating_cash_flow": ("Operating Cash Flow", "Cash Flow From Continuing Operating Activities"),
    "free_cash_flow": ("Free Cash Flow",),
}

PER_SHARE_METRICS = ("eps_ttm", "eps_forward", "book_value_per_share")


def _f(value) -> float | None:
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    return out if math.isfinite(out) else None


def _statement_series(frames: list[pd.DataFrame], labels: tuple[str, ...], dates: list) -> list[float | None]:
    for frame in frames:
        if frame is None or frame.empty:
            continue
        for label in labels:
            if label in frame.index:
                row = frame.loc[label]
                return [_f(row.get(d)) for d in dates]
    return [None] * len(dates)


def build_statements(income: pd.DataFrame, balance: pd.DataFrame, cashflow: pd.DataFrame) -> Statements:
    frames = [f for f in (income, balance, cashflow) if f is not None and not f.empty]
    if not frames:
        return Statements()
    # Use the income statement's fiscal years as the reference timeline.
    reference = income if income is not None and not income.empty else frames[0]
    dates = sorted(reference.columns, reverse=True)

    def aligned(frame: pd.DataFrame | None) -> pd.DataFrame | None:
        if frame is None or frame.empty:
            return frame
        # Match columns by fiscal year, since balance-sheet dates can differ by a few days.
        by_year = {pd.Timestamp(c).year: c for c in frame.columns}
        cols = {d: by_year.get(pd.Timestamp(d).year) for d in dates}
        return pd.DataFrame({d: frame[c] if c is not None else None for d, c in cols.items()})

    aligned_frames = [aligned(f) for f in (income, balance, cashflow)]
    items = {key: _statement_series(aligned_frames, labels, dates) for key, labels in STATEMENT_ROWS.items()}
    return Statements(years=[pd.Timestamp(d).year for d in dates], items=items)


class YahooProvider:
    name = "Yahoo Finance (live)"

    def __init__(self, history_period: str = "5y"):
        import yfinance  # imported lazily so the demo mode works without it

        self._yf = yfinance
        self.history_period = history_period
        self._fx_cache: dict[tuple[str, str], float | None] = {}
        self._live_macro: dict[str, dict] = {}

    # ------------------------------------------------------------------ helpers
    def _fx(self, base: str, quote: str) -> float | None:
        """Units of ``quote`` per one ``base``."""
        if base == quote:
            return 1.0
        key = (base, quote)
        if key not in self._fx_cache:
            symbol = f"{quote}=X" if base == "USD" else f"{base}{quote}=X"
            try:
                hist = self._yf.Ticker(symbol).history(period="5d")
                self._fx_cache[key] = _f(hist["Close"].dropna().iloc[-1]) if not hist.empty else None
            except Exception as exc:  # noqa: BLE001 - network/parsing errors
                log.warning("FX lookup %s failed: %s", symbol, exc)
                self._fx_cache[key] = None
        return self._fx_cache[key]

    # ------------------------------------------------------------------ size ranking
    def get_market_caps(self, tickers: list[str], workers: int = 6) -> dict[str, float]:
        """Current market caps in USD billions (one light quote request per ticker, in parallel).

        Tickers that fail are left out, so callers fall back to the reference value.
        """
        from concurrent.futures import ThreadPoolExecutor

        def one(ticker: str) -> tuple[str, float | None]:
            try:
                fast = self._yf.Ticker(ticker).fast_info
                cap, currency = _f(fast["marketCap"]), fast["currency"] or "USD"
            except Exception as exc:  # noqa: BLE001
                log.info("Market cap unavailable for %s: %s", ticker, exc)
                return ticker, None
            pence = currency in ("GBp", "GBX")
            rate = self._fx("GBP" if pence else currency.upper(), "USD")
            if cap is None or not rate:
                return ticker, None
            return ticker, cap * rate / (100 if pence else 1) / 1e9

        with ThreadPoolExecutor(max_workers=workers) as pool:
            return {t: v for t, v in pool.map(one, tickers) if v}

    # ------------------------------------------------------------------ stock
    def get_stock(self, ticker: str) -> StockData:
        t = self._yf.Ticker(ticker)
        try:
            prices = t.history(period=self.history_period, auto_adjust=False)
            info = t.info or {}
        except Exception as exc:  # noqa: BLE001
            raise DataError(f"Could not download data for {ticker}: {exc}") from exc
        if prices is None or prices.empty:
            raise DataError(f"No price history for {ticker}. Check the symbol.")

        prices = prices[["Open", "High", "Low", "Close", "Volume"]].copy()
        prices.index = pd.DatetimeIndex(prices.index).tz_localize(None)
        dividends = t.dividends if t.dividends is not None else pd.Series(dtype=float)
        if not dividends.empty:
            dividends.index = pd.DatetimeIndex(dividends.index).tz_localize(None)

        currency = info.get("currency") or "USD"
        scale = 1.0
        if currency in ("GBp", "GBX", "ILA", "ZAc"):  # quoted in minor units
            scale = 0.01
            currency = {"GBp": "GBP", "GBX": "GBP", "ILA": "ILS", "ZAc": "ZAR"}[currency]
            prices[["Open", "High", "Low", "Close"]] *= scale
            dividends = dividends * scale
        financial_currency = info.get("financialCurrency") or currency
        fin_to_trade = self._fx(financial_currency, currency) or 1.0

        universe = config.lookup(ticker)
        country = universe[2] if universe else config.country_for_ticker(ticker)
        profile = CompanyProfile(
            ticker=ticker,
            name=info.get("longName") or info.get("shortName") or (universe[0] if universe else ticker),
            country=country,
            sector=info.get("sector") or (universe[1] if universe else "Unknown"),
            industry=info.get("industry") or "",
            currency=currency,
            financial_currency=financial_currency,
            exchange=info.get("exchange") or "",
            summary=info.get("longBusinessSummary") or "",
            fin_to_trade_fx=fin_to_trade,
        )

        price = _f(prices["Close"].iloc[-1])
        ttm_div = 0.0
        if not dividends.empty:
            last_date = prices.index[-1]
            ttm_mask = (dividends.index > last_date - pd.Timedelta(days=365)) & (dividends.index <= last_date)
            ttm_div = float(dividends[ttm_mask].sum())
        dividend_yield = ttm_div / price if price and ttm_div else (_f(info.get("trailingAnnualDividendYield")) or 0.0)
        de = _f(info.get("debtToEquity"))
        five_year_yield = _f(info.get("fiveYearAvgDividendYield"))

        metrics = Metrics(
            price=price,
            market_cap=_f(info.get("marketCap")),
            revenue=_f(info.get("totalRevenue")),
            net_income=_f(info.get("netIncomeToCommon")),
            eps_ttm=_f(info.get("trailingEps")),
            eps_forward=_f(info.get("forwardEps")),
            book_value_per_share=_f(info.get("bookValue")),
            pe=_f(info.get("trailingPE")),
            forward_pe=_f(info.get("forwardPE")),
            pb=_f(info.get("priceToBook")),
            peg=_f(info.get("trailingPegRatio") or info.get("pegRatio")),
            ps=_f(info.get("priceToSalesTrailing12Months")),
            ev_ebitda=_f(info.get("enterpriseToEbitda")),
            roe=_f(info.get("returnOnEquity")),
            roa=_f(info.get("returnOnAssets")),
            gross_margin=_f(info.get("grossMargins")),
            operating_margin=_f(info.get("operatingMargins")),
            net_margin=_f(info.get("profitMargins")),
            debt_to_equity=de / 100 if de is not None else None,  # Yahoo reports a percentage
            current_ratio=_f(info.get("currentRatio")),
            quick_ratio=_f(info.get("quickRatio")),
            revenue_growth=_f(info.get("revenueGrowth")),
            earnings_growth=_f(info.get("earningsGrowth") or info.get("earningsQuarterlyGrowth")),
            free_cash_flow=_f(info.get("freeCashflow")),
            operating_cash_flow=_f(info.get("operatingCashflow")),
            total_debt=_f(info.get("totalDebt")),
            total_cash=_f(info.get("totalCash")),
            shares_outstanding=_f(info.get("sharesOutstanding")),
            beta=_f(info.get("beta")),
            dividend_rate=ttm_div or None,
            dividend_yield=dividend_yield,
            payout_ratio=_f(info.get("payoutRatio")),
            five_year_avg_dividend_yield=five_year_yield / 100 if five_year_yield is not None else None,
            high_52w=_f(info.get("fiftyTwoWeekHigh")),
            low_52w=_f(info.get("fiftyTwoWeekLow")),
            target_mean_price=_f(info.get("targetMeanPrice")),
            recommendation_mean=_f(info.get("recommendationMean")),
        )
        if scale != 1.0:
            for attr in ("high_52w", "low_52w", "target_mean_price"):
                value = getattr(metrics, attr)
                setattr(metrics, attr, value * scale if value is not None else None)
        # Per-share figures come in the reporting currency; express them in the trading currency.
        if fin_to_trade != 1.0:
            for attr in PER_SHARE_METRICS:
                value = getattr(metrics, attr)
                setattr(metrics, attr, value * fin_to_trade if value is not None else None)
        if metrics.pe is None and metrics.eps_ttm and metrics.eps_ttm > 0 and price:
            metrics.pe = price / metrics.eps_ttm
        if metrics.pb is None and metrics.book_value_per_share and price:
            metrics.pb = price / metrics.book_value_per_share

        try:
            statements = build_statements(t.income_stmt, t.balance_sheet, t.cashflow)
            if fin_to_trade != 1.0:
                statements.items["eps"] = [v * fin_to_trade if v is not None else None for v in statements.items.get("eps", [])]
        except Exception as exc:  # noqa: BLE001
            log.warning("Statements unavailable for %s: %s", ticker, exc)
            statements = Statements()

        return StockData(profile, metrics, statements, prices, dividends)

    # ------------------------------------------------------------------ news
    def get_news(self, ticker: str, company_name: str, limit: int = 25) -> list[NewsItem]:
        items: list[NewsItem] = []
        try:
            for raw in self._yf.Ticker(ticker).news or []:
                item = _parse_yahoo_news(raw)
                if item:
                    items.append(item)
        except Exception as exc:  # noqa: BLE001
            log.warning("Yahoo news failed for %s: %s", ticker, exc)
        entry = config.lookup(ticker)
        # The universe keeps the name people use ("Taesa"), not the legal one.
        name = short_company_name(entry[0] if entry else company_name)
        items.extend(google_news(f'"{name}" stock', limit))
        if ticker.upper().endswith(".SA"):
            # Brazilian outlets cover B3 companies far better than English-language feeds.
            code = ticker.upper().removesuffix(".SA")
            items.extend(google_news(f'"{name}" OR {code} ações', limit, language="pt-BR"))
        return dedupe(items)[:limit]

    # ------------------------------------------------------------------ macro
    def get_macro(self, country: str, overrides: dict | None = None) -> MacroContext:
        cfg = config.COUNTRIES.get(country, config.COUNTRIES["United States"])
        if cfg.name not in self._live_macro:
            self._live_macro[cfg.name] = macro_live.fetch_country(cfg.name)
        rates = macro_live.resolve(cfg.name, self._live_macro[cfg.name], overrides)

        fx_symbol = "DX-Y.NYB" if cfg.currency == "USD" else f"{cfg.currency}=X"
        usd_per_local, fx_change = (1.0 if cfg.currency == "USD" else None), None
        try:
            fx = self._yf.Ticker(fx_symbol).history(period="1y")["Close"].dropna()
            if len(fx) > 126:
                change = float(fx.iloc[-1] / fx.iloc[-126] - 1)
                # DXY up = dollar stronger; X=X up = local currency weaker.
                fx_change = -change if cfg.currency == "USD" else change
                if cfg.currency != "USD":
                    usd_per_local = 1 / float(fx.iloc[-1])
        except Exception as exc:  # noqa: BLE001
            log.warning("FX history failed for %s: %s", fx_symbol, exc)

        try:
            bench = self._yf.Ticker(cfg.benchmark).history(period="2y")["Close"]
            bench.index = pd.DatetimeIndex(bench.index).tz_localize(None)
        except Exception as exc:  # noqa: BLE001
            log.warning("Benchmark history failed: %s", exc)
            bench = None

        return MacroContext(
            country=cfg.name,
            currency=cfg.currency,
            policy_rate=rates.values["policy_rate"],
            long_term_yield=rates.values["long_term_yield"],
            inflation=rates.values["inflation"],
            usd_per_local=usd_per_local,
            fx_change_6m=fx_change,
            benchmark=cfg.benchmark,
            benchmark_prices=bench,
            sources=rates.sources,
            as_of=rates.as_of,
        )


# ---------------------------------------------------------------------- news helpers


def _parse_yahoo_news(raw: dict) -> NewsItem | None:
    """Handle both the legacy flat format and the newer ``content`` envelope."""
    content = raw.get("content") if isinstance(raw.get("content"), dict) else raw
    title = content.get("title")
    if not title:
        return None
    published = None
    if content.get("pubDate"):
        try:
            published = datetime.fromisoformat(content["pubDate"].replace("Z", "+00:00"))
        except ValueError:
            published = None
    elif raw.get("providerPublishTime"):
        published = datetime.fromtimestamp(raw["providerPublishTime"], tz=timezone.utc)
    provider = content.get("provider")
    publisher = provider.get("displayName") if isinstance(provider, dict) else raw.get("publisher", "")
    url = ""
    for key in ("canonicalUrl", "clickThroughUrl"):
        if isinstance(content.get(key), dict) and content[key].get("url"):
            url = content[key]["url"]
            break
    url = url or raw.get("link", "")
    return NewsItem(
        title=title,
        publisher=publisher or "",
        url=url,
        published=published,
        summary=content.get("summary", "") or "",
        source="Yahoo Finance",
    )


GOOGLE_NEWS_EDITIONS = {"en-US": "hl=en-US&gl=US&ceid=US:en", "pt-BR": "hl=pt-BR&gl=BR&ceid=BR:pt-419"}

_NAME_SUFFIXES = re.compile(
    r"\s*(?:\(.*?\)|,?\s+(?:S\.?A\.?|Inc\.?|Corp(?:oration)?\.?|Ltd\.?|plc|N\.V\.|AG|SE|Holding|"
    r"Participações|Empreendimentos e Participações))+\s*$",
    re.IGNORECASE,
)


def short_company_name(name: str) -> str:
    """'Petróleo Brasileiro S.A. - Petrobras' -> 'Petrobras'; 'Vale S.A.' -> 'Vale'."""
    name = re.sub(r"\s*\(.*?\)", "", name)
    if " - " in name:
        name = name.split(" - ")[-1]
    return _NAME_SUFFIXES.sub("", name).strip() or name


def google_news(query: str, limit: int = 20, language: str = "en-US") -> list[NewsItem]:
    try:
        import feedparser
    except ImportError:
        return []
    edition = GOOGLE_NEWS_EDITIONS.get(language, GOOGLE_NEWS_EDITIONS["en-US"])
    url = f"https://news.google.com/rss/search?q={quote_plus(query)}+when:30d&{edition}"
    try:
        feed = feedparser.parse(url)
    except Exception as exc:  # noqa: BLE001
        log.warning("Google News failed: %s", exc)
        return []
    items = []
    for entry in feed.entries[:limit]:
        published = None
        if entry.get("published"):
            try:
                published = parsedate_to_datetime(entry.published)
            except (TypeError, ValueError):
                published = None
        title = entry.get("title", "")
        publisher = entry.get("source", {}).get("title", "") if isinstance(entry.get("source"), dict) else ""
        if publisher and title.endswith(f" - {publisher}"):
            title = title[: -len(publisher) - 3]
        items.append(
            NewsItem(title=title, publisher=publisher, url=entry.get("link", ""), published=published, source="Google News")
        )
    return items


# Quote and data pages that news searches return alongside articles.
_NOT_NEWS = re.compile(r"stock price,? news,? quote|price,? news,? quote|market cap\s*[–-]|cotação e histórico", re.IGNORECASE)


def dedupe(items: list[NewsItem]) -> list[NewsItem]:
    seen, unique = set(), []
    for item in items:
        if _NOT_NEWS.search(item.title):
            continue
        key = "".join(ch for ch in item.title.lower() if ch.isalnum())[:80]
        if key and key not in seen:
            seen.add(key)
            unique.append(item)
    unique.sort(key=lambda i: i.published or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
    return unique
