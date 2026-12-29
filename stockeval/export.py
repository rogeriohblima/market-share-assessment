"""Export live data as JSON for the StockEval web version (Claude artifact).

Usage:
    uv run stockeval-export AAPL PETR4.SA ITUB4.SA -o stockeval-data.json
    uv run stockeval-export --demo KO PEP              # synthetic data, offline
    uv run stockeval-export --country Brazil --largest 10        # ten largest B3 companies
    uv run stockeval-export --country Brazil --sector Utilities  # one sector, largest first
    uv run stockeval-export --country Brazil --per-sector 1      # the leader of each sector

B3 tickers may omit the .SA suffix (PETR4 = PETR4.SA).

The artifact cannot reach the internet, so data is fetched here and imported there.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date

import pandas as pd

from stockeval import config
from stockeval.analysis import dividends, fundamentals, graham
from stockeval.analysis.base import is_number
from stockeval.data.provider import DataError
from stockeval.models import MacroContext, StockData

FORMAT_VERSION = 1


def _r(value, digits: int = 6):
    return round(float(value), digits) if is_number(value) else None


def stock_payload(stock: StockData, macro: MacroContext, news: list) -> dict:
    m = stock.metrics
    yearly = dividends.annual_dividends(stock.dividends)
    net_income = [v for v in stock.statements.series("net_income") if is_number(v)]
    f_score = fundamentals.piotroski(stock.statements)
    cap_usd = m.market_cap * macro.usd_per_local if is_number(m.market_cap) and macro.usd_per_local else None
    closes = stock.prices["Close"].dropna().iloc[-3 * 252 :]
    return {
        "ticker": stock.ticker,
        "name": stock.profile.name,
        "country": stock.profile.country,
        "sector": stock.profile.sector,
        "currency": stock.profile.currency,
        "m": {
            "price": _r(m.price),
            "eps": _r(m.eps_ttm),
            "bvps": _r(m.book_value_per_share),
            "pe": _r(m.pe),
            "pb": _r(m.pb),
            "evEbitda": _r(m.ev_ebitda),
            "peg": _r(m.peg),
            "roe": _r(m.roe),
            "roa": _r(m.roa),
            "netMargin": _r(m.net_margin),
            "opMargin": _r(m.operating_margin),
            "de": _r(m.debt_to_equity),
            "currentRatio": _r(m.current_ratio),
            "revGrowth": _r(m.revenue_growth),
            "epsGrowth": _r(m.earnings_growth),
            "epsCagr": _r(graham._estimated_growth(stock)),
            "fcfYield": _r(m.fcf_yield),
            "divYield": _r(m.dividend_yield),
            "payout": _r(m.payout_ratio),
            "divYears": graham._dividend_years(stock.dividends),
            "divCagr": _r(dividends.dividend_cagr(yearly)),
            "avgDiv5y": _r(yearly.iloc[-5:].mean()) if not yearly.empty else None,
            "mcapUsdB": _r(cap_usd / 1e9 if cap_usd else None, 3),
            "profitableYears": sum(v > 0 for v in net_income) if net_income else None,
            "totalYears": len(net_income) or None,
            "piotroski": round(f_score.score / f_score.evaluated * 9, 1) if f_score and f_score.evaluated >= 5 else None,
            "altmanZ": _r(fundamentals.altman_z(stock), 3),
            "targetPrice": _r(m.target_mean_price),
        },
        "prices": [[d.strftime("%Y-%m-%d"), _r(c, 4)] for d, c in closes.items()],
        "news": [
            {
                "date": n.published.date().isoformat() if n.published else None,
                "title": n.title,
                "publisher": n.publisher,
                "url": n.url,
            }
            for n in news[:20]
        ],
        "synthetic": stock.is_synthetic,
    }


def macro_payload(macro: MacroContext) -> dict:
    regime = None
    if macro.benchmark_prices is not None and len(macro.benchmark_prices.dropna()) > 200:
        bench = macro.benchmark_prices.dropna()
        regime = float(bench.iloc[-1] / bench.rolling(200).mean().iloc[-1] - 1)
    return {
        "policy": _r(macro.policy_rate),
        "lt": _r(macro.long_term_yield),
        "inflation": _r(macro.inflation),
        "fx6m": _r(macro.fx_change_6m),
        "regime": _r(regime),
        "sources": macro.sources,
        "asOf": {k: v.isoformat() for k, v in macro.as_of.items()},
    }


def build(tickers: list[str], provider) -> dict:
    stocks, macros, errors = [], {}, []
    for ticker in tickers:
        try:
            stock = provider.get_stock(ticker)
        except (DataError, Exception) as exc:  # noqa: BLE001
            errors.append(f"{ticker}: {exc}")
            continue
        country = stock.profile.country if stock.profile.country in config.COUNTRIES else "United States"
        if country not in macros:
            macros[country] = provider.get_macro(country)
        try:
            news = provider.get_news(ticker, stock.profile.name)
        except Exception:  # noqa: BLE001
            news = []
        stocks.append(stock_payload(stock, macros[country], news))
    return {
        "stockeval": FORMAT_VERSION,
        "generated": date.today().isoformat(),
        "stocks": stocks,
        "macro": {c: macro_payload(m) for c, m in macros.items()},
        "errors": errors,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("tickers", nargs="*", help="Yahoo Finance symbols, e.g. AAPL PETR4 HSBA.L")
    parser.add_argument("--country", action="append", help="universe country (repeatable), e.g. Brazil")
    parser.add_argument("--sector", action="append", help="universe sector (repeatable), e.g. Utilities")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--largest", type=int, metavar="N", help="the N largest companies")
    group.add_argument("--per-sector", type=int, metavar="K", help="the K largest companies of each sector")
    parser.add_argument("--demo", action="store_true", help="use synthetic offline data")
    parser.add_argument("-o", "--output", help="write to this file instead of stdout")
    args = parser.parse_args(argv)

    if args.demo:
        from stockeval.data.demo import DemoProvider

        provider = DemoProvider()
    else:
        from stockeval.data.yahoo import YahooProvider

        provider = YahooProvider()

    tickers = [config.normalize_ticker(t) for t in args.tickers]
    if args.country or args.sector or args.largest or args.per_sector:
        pool = config.filter_universe(args.country, args.sector)
        caps = provider.get_market_caps(pool)
        if args.per_sector:
            picked = config.select_stocks("sector_leaders", args.country, args.sector, per_sector=args.per_sector, live_caps=caps)
        else:
            picked = config.select_stocks("largest", args.country, args.sector, top_n=args.largest or len(pool), live_caps=caps)
        tickers += picked
    tickers = list(dict.fromkeys(tickers))
    if not tickers:
        parser.error("give tickers or a universe selection (--country / --sector / --largest / --per-sector)")
    payload = build(tickers, provider)
    text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    if args.output:
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(text)
    else:
        sys.stdout.write(text)
    for error in payload["errors"]:
        print(f"warning: {error}", file=sys.stderr)
    return 0 if payload["stocks"] else 1


if __name__ == "__main__":
    pd.options.mode.chained_assignment = None
    raise SystemExit(main())
