# StockEval — Independent Stock Evaluation

[![CI](https://github.com/rogeriohblima/market-share-assessment/actions/workflows/ci.yml/badge.svg)](https://github.com/rogeriohblima/market-share-assessment/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)
[![uv](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/uv/main/assets/badge/v0.json)](https://github.com/astral-sh/uv)
![License](https://img.shields.io/badge/license-MIT-green)

StockEval scores stocks from several global exchanges **against your own investment objective**:
short-term trading, long-term value investing, dividend income or pure chart-based growth.
Every score is transparent: you can see which signal produced it, which value it used and why it matters.

![Ranking](docs/ranking.png)

## Features

| Area | What it does |
|---|---|
| **Objective-driven scoring** | Four investment profiles weight eight analysis modules differently; weights can be customized. |
| **Benjamin Graham** | Defensive-investor checklist from *The Intelligent Investor*, Graham Number, revised Graham formula and margin of safety. |
| **Fundamentals** | ROE, ROA, margins, leverage, liquidity, free-cash-flow yield, growth, P/E, EV/EBITDA, PEG, **Piotroski F-Score**, **Altman Z-Score**. |
| **Dividends** | Yield and spread over the local 10-year bond, payout, FCF coverage, dividend growth, payment history, **Bazin fair price**. |
| **Chart analysis** | Candlesticks, SMA 50/200, Bollinger bands, RSI, MACD, log-linear trend regression and a 12-month **Monte Carlo** projection. |
| **Competitors** | Percentile ranking against same-sector peers (same country first, then other markets). |
| **Macro context** | Real interest rates × sector rate sensitivity, equity risk premium, currency trend × sector FX exposure, market regime, inflation. |
| **News** | Headlines from Yahoo Finance and Google News scored with VADER plus finance phrase rules, classified by event type and weighted by recency. Brazilian stocks also get Portuguese headlines from Google News Brasil, scored with a Portuguese finance lexicon. |
| **Selection** | Choose **countries** (US, Brazil, UK, Germany, France, Japan, Canada), then the **largest companies**, every company in chosen **sectors**, the **largest companies of each sector**, or pick by hand. Size is ranked by current market cap (USD). Any Yahoo Finance symbol can be added. |
| **Brazil (B3)** | About 100 B3 companies across all 11 sectors (one share class per company), Selic and IPCA from Banco Central do Brasil, BRL and Ibovespa context, Bazin's fair price, and B3 tickers typed without `.SA` (`PETR4`, `TAEE11`). |
| **Languages** | English and Brazilian Portuguese in both the Streamlit app and the web version (language switch, `?lang=pt` link, or the browser language). Every label, signal, comment and summary is translated, and numbers use the Brazilian format in Portuguese. |
| **Demo mode** | Deterministic synthetic data so the app runs offline (and in CI). |

| Stock detail | Chart analysis |
|---|---|
| ![Detail](docs/detail.png) | ![Chart](docs/chart.png) |

*Screenshots use demo mode (simulated data).*

## Quick start

Dependencies are managed with [uv](https://docs.astral.sh/uv/) (`uv.lock` pins every version).

```bash
git clone https://github.com/rogeriohblima/market-share-assessment.git
cd market-share-assessment
uv sync                     # creates .venv with app + dev dependencies
uv run streamlit run app.py
```

Choose **Live** in the sidebar for real data (internet required) or **Demo** for offline simulated data.

## Deploy to Streamlit Community Cloud

The repository is ready for [Streamlit Community Cloud](https://streamlit.io/cloud), which installs
dependencies straight from `uv.lock`:

1. Sign in at [share.streamlit.io](https://share.streamlit.io) with GitHub (or press **Deploy** in a local run).
2. Create an app from `rogeriohblima/market-share-assessment`, branch `main`, main file `app.py`.
3. Under *Advanced settings*, choose Python 3.13 (any version ≥ 3.11 works).

Every push to `main` redeploys the app. Yahoo Finance may rate-limit cloud servers; when that happens the app
says so and the **Demo** data source still works. Macro data comes from FRED, the Banco Central do Brasil,
the ECB and the Bank of Canada, which do not need API keys.

## Web version (runs inside Claude or any browser)

`web/index.html` is a self-contained JavaScript port of the scoring engine, published as a Claude artifact.
Open it directly in a browser, or use it in Claude, where it also asks Claude to rate each headline's
market impact and to explain a stock's score.

Pages hosted in Claude cannot reach the internet, so live data is fetched with the exporter and imported:

```bash
uv run stockeval-export AAPL PETR4 ITUB4 -o stockeval-data.json   # then "Import data" in the page
uv run stockeval-export --country Brazil --largest 10 -o b3-top10.json
uv run stockeval-export --country Brazil --sector Utilities -o b3-utilities.json
uv run stockeval-export --country Brazil --per-sector 1 -o b3-leaders.json
```

You can also add stocks by hand: paste a price-history CSV (Yahoo Finance or stooq) and type the ratios.

## How the score works

1. Each module returns signals scored 0–100 (linear mappings between a "bad" and a "good" threshold, documented in code).
2. A module's score is the weighted mean of the signals that had data.
3. The overall score is the weighted mean of the modules, using the objective's weights.
   Missing modules have their weight redistributed; **data coverage** shows how complete the inputs were.

| Module | Short-term | Long-term | Dividends | Chart |
|---|---|---|---|---|
| Fundamentals | 10% | 25% | 20% | – |
| Graham value | – | 20% | 10% | – |
| Dividends | – | 5% | 40% | – |
| Technical momentum | 35% | 5% | 5% | 45% |
| Growth potential | 10% | 15% | 5% | 55% |
| Peer comparison | 10% | 10% | 5% | – |
| Macro environment | 15% | 10% | 10% | – |
| News sentiment | 20% | 10% | 5% | – |

Verdicts: ≥ 75 *Strong fit*, ≥ 60 *Good fit*, ≥ 45 *Neutral*, ≥ 30 *Weak fit*, otherwise *Poor fit*.

### Key formulas

- **Graham Number** = √(22.5 × EPS × book value per share)
- **Graham formula** V = EPS × (8.5 + 2g) × 4.4 / Y — g = historical EPS growth (capped at 15%), Y = local 10y yield + 1 pp
- **Bazin fair price** = average annual dividend (5y) / required yield (6% default)
- **Altman Z** = 1.2·WC/TA + 1.4·RE/TA + 3.3·EBIT/TA + 0.6·MV/TL + 1.0·Sales/TA
- **Monte Carlo** — 2,000 GBM paths, 3-year historical volatility, drift shrunk 50% towards zero

## Project structure

```
app.py                      Streamlit UI
stockeval/
  config.py                 Stock universe, country macro references, sector sensitivities
  i18n.py                   English/Portuguese interface and analysis-text translation
  models.py                 Data classes (profile, metrics, statements, news, macro)
  engine.py                 Orchestrates data fetching, peers, news and scoring
  export.py                 JSON exporter for the web version
  data/
    yahoo.py                Live provider: yfinance + Google News RSS (currency normalization)
    macro_live.py           Live rates and inflation from FRED, BCB, ECB and Bank of Canada
    demo.py                 Deterministic synthetic provider
  analysis/
    base.py                 Scoring primitives (Signal, ComponentScore)
    graham.py, fundamentals.py, dividends.py, technical.py,
    peers.py, macro.py, news.py, scoring.py
  ui/charts.py              Plotly figures
tests/                      pytest suite (no network needed)
web/index.html              Browser / Claude artifact version
```

## Data notes and limitations

- Live data comes from Yahoo Finance through the unofficial `yfinance` library; it can be rate-limited or incomplete,
  especially for non-US companies. Free statements cover about four years, so Graham's 10- and 20-year tests use
  the history that is available.
- Policy rates, 10-year yields and inflation are fetched live from official, key-free sources —
  FRED (US), Banco Central do Brasil (Selic, IPCA), the ECB (deposit rate, German/French 10y) and the
  Bank of Canada. Each value is compared with the reference figures in `config.py` (reviewed on
  `MACRO_REFERENCE_DATE`, each with its own observation date) and the newer observation wins; stale live
  series are discarded. The UK and Japan, and Brazil's 10-year yield, use the reference figures.
  The sidebar shows the source and date of every value, and any value can be overridden.
- Sector sensitivities to rates and FX are documented heuristics, not estimated betas.
- News sentiment is lexicon- and rule-based (English, plus a Portuguese lexicon for Brazilian headlines).
- The size ranking starts from reference market caps in `config.py` (`MARKET_CAP_REFERENCE_DATE`); in live
  mode they are refreshed from Yahoo Finance, and a live value more than 4× away from the reference is
  treated as a data error and ignored.

## Development

```bash
uv run pytest -q           # tests
uv run ruff check .        # lint
uv run ruff format .       # format
uv add <package>           # add a runtime dependency
uv add --dev <package>     # add a dev dependency
uv lock --upgrade          # refresh pinned versions
```

## Disclaimer

StockEval is an educational project. Nothing it produces is investment advice.

## License

MIT
