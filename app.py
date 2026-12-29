"""StockEval — Streamlit front end.

Run with:  streamlit run app.py
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from stockeval import config
from stockeval.analysis.base import verdict
from stockeval.analysis.scoring import COMPONENT_LABELS, COMPONENTS, PROFILES
from stockeval.data import macro_live
from stockeval.data.demo import DemoProvider
from stockeval.engine import AnalysisSettings, Engine, StockAnalysis
from stockeval.models import Objective
from stockeval.ui import charts

st.set_page_config(page_title="StockEval — Independent Stock Analysis", page_icon="📈", layout="wide")

DISCLAIMER = (
    "StockEval is an educational tool. Scores are produced by transparent heuristics on public "
    "data and are **not investment advice**. Always do your own research."
)


@st.cache_data(ttl=6 * 3600, show_spinner="Fetching current interest rates and inflation...")
def current_rates(source: str, country: str) -> macro_live.ResolvedRates:
    live = macro_live.fetch_country(country) if source == "live" else None
    return macro_live.resolve(country, live)


@st.cache_data(ttl=6 * 3600, show_spinner="Ranking companies by current market cap...")
def current_market_caps(tickers: tuple[str, ...]) -> dict[str, float]:
    return get_engine("live").provider.get_market_caps(list(tickers))


@st.cache_resource(ttl=3600, show_spinner=False)
def get_engine(source: str) -> Engine:
    if source == "demo":
        return Engine(DemoProvider())
    from stockeval.data.yahoo import YahooProvider

    return Engine(YahooProvider())


# ----------------------------------------------------------------------------- sidebar


def sidebar() -> tuple[str, list[str], AnalysisSettings, bool]:
    st.sidebar.title("📈 StockEval")
    source = st.sidebar.radio(
        "Data source",
        ["live", "demo"],
        format_func=lambda s: "Live — Yahoo Finance & Google News" if s == "live" else "Demo — synthetic offline data",
        help="Demo mode generates deterministic simulated data so the app works without internet access.",
    )

    objective = st.sidebar.selectbox(
        "Investment objective",
        list(Objective),
        index=1,
        format_func=lambda o: o.label,
        help="The objective sets how much each analysis contributes to the final score.",
    )

    st.sidebar.subheader("Stock selection")
    countries = st.sidebar.multiselect("Countries", list(config.UNIVERSE), default=["United States"])
    mode = st.sidebar.radio(
        "Select",
        list(config.SELECTION_MODES),
        format_func=config.SELECTION_MODES.get,
        help="Size is ranked by market capitalization, converted to US dollars.",
    )
    sectors: list[str] = []
    top_n, per_sector = 10, 2
    if mode == "largest":
        top_n = st.sidebar.slider("Number of companies", 3, 30, 10)
    elif mode == "sector":
        sectors = st.sidebar.multiselect("Sectors", list(config.SECTORS), default=["Financial Services"])
        top_n = st.sidebar.slider("Up to", 1, 30, 10, help="Largest companies of the chosen sectors first.")
    elif mode == "sector_leaders":
        per_sector = st.sidebar.slider("Companies per sector", 1, 5, 1)
        sectors = st.sidebar.multiselect("Only these sectors (optional)", list(config.SECTORS))
    else:
        sectors = st.sidebar.multiselect("Sectors", list(config.SECTORS))

    live_caps: dict[str, float] | None = None
    if source == "live" and mode != "manual":
        if st.sidebar.checkbox(
            "Rank by current market cap",
            value=True,
            help=f"Off: use reference market caps from {config.MARKET_CAP_REFERENCE_DATE} (faster).",
        ):
            live_caps = current_market_caps(tuple(config.filter_universe(countries, sectors)))

    names = {t: n for t, n, _s, _c in config.all_universe_entries()}
    pool = config.select_stocks("manual", countries, sectors, live_caps=live_caps)
    if mode == "manual":
        picks = pool[:5]
    else:
        picks = config.select_stocks(mode, countries, sectors, top_n, per_sector, live_caps)
        if mode == "sector":
            picks = picks[:top_n]
    tickers = st.sidebar.multiselect(
        "Stocks",
        pool,
        default=picks,
        format_func=lambda t: f"{t.removesuffix('.SA')} — {names.get(t, t)}",
        key=f"stocks_{mode}_{countries}_{sectors}_{top_n}_{per_sector}_{bool(live_caps)}",
        help="Pre-filled from the selection above; add or remove stocks freely.",
    )
    custom = st.sidebar.text_input(
        "Other tickers (comma separated)",
        placeholder="e.g. NFLX, PETR3, BBDC3, ASML.AS",
        help="Yahoo Finance symbols. Brazilian B3 tickers work without the .SA suffix.",
    )
    extra = [config.normalize_ticker(t) for t in custom.split(",") if t.strip()]
    selected = list(dict.fromkeys(tickers + extra))

    with st.sidebar.expander("Score weights"):
        st.caption(f"Defaults for **{objective.label}**. Weights are normalized automatically.")
        profile = PROFILES[objective]
        weights = {
            key: st.slider(COMPONENT_LABELS[key], 0, 60, int(profile[key]), 5, key=f"w_{objective.value}_{key}")
            for key in COMPONENTS
        }

    selected_countries = sorted({config.country_for_ticker(t) for t in selected}) or countries
    overrides: dict[str, dict] = {}
    with st.sidebar.expander("Macro assumptions"):
        st.caption(
            "Current values: official live sources where available (FRED, Banco Central do Brasil, ECB, "
            f"Bank of Canada), otherwise reference figures reviewed on {config.MACRO_REFERENCE_DATE}. "
            "The newer observation wins. Edit any value to override it."
        )
        labels = {"policy_rate": "Policy %", "long_term_yield": "10y %", "inflation": "CPI %"}
        for country in selected_countries:
            current = current_rates(source, country)
            st.markdown(f"**{country}** ({config.COUNTRIES[country].currency})")
            changed = {}
            for col, name in zip(st.columns(3), labels, strict=True):
                default = round(current.values[name] * 100, 3)
                value = col.number_input(labels[name], value=default, step=0.05, format="%.2f", key=f"{name}_{country}_{default}")
                if abs(value - default) > 1e-9:
                    changed[name] = value / 100
            st.caption(
                " · ".join(f"{labels[n].split(' ')[0]}: {current.sources[n]}, {current.as_of[n]:%Y-%m-%d}" for n in labels)
            )
            if changed:
                overrides[country] = changed

    with st.sidebar.expander("Advanced"):
        bazin = st.number_input("Bazin required dividend yield %", 2.0, 15.0, 6.0, 0.5) / 100
        peer_count = st.slider("Competitors per stock", 0, 8, 5)
        include_news = st.checkbox("Fetch and analyze news", value=True)

    run = st.sidebar.button("Run analysis", type="primary", width="stretch", disabled=not selected)
    settings = AnalysisSettings(
        objective=objective,
        weights=weights,
        macro_overrides=overrides,
        bazin_yield=bazin,
        peer_count=peer_count,
        include_news=include_news,
    )
    return source, selected, settings, run


# ----------------------------------------------------------------------------- helpers


def score_badge(score: float | None) -> str:
    if score is None:
        return "⚪ n/a"
    icon = "🟢" if score >= 60 else "🟡" if score >= 45 else "🟠" if score >= 30 else "🔴"
    return f"{icon} {score:.0f} — {verdict(score)}"


def signals_frame(component) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "Signal": s.name,
                "Value": s.value,
                "Score": None if s.score is None else round(s.score),
                "Why it matters": s.comment,
            }
            for s in component.signals
        ]
    )


def score_column(label: str = "Score"):
    return st.column_config.ProgressColumn(label, min_value=0, max_value=100, format="%d")


# ----------------------------------------------------------------------------- tabs


def ranking_tab(results: list[StockAnalysis]) -> None:
    objective = results[0].card.objective
    st.subheader(f"Ranking for {objective.label.lower()}")
    rows = []
    for a in results:
        row = {
            "Ticker": a.stock.ticker,
            "Company": a.stock.profile.name,
            "Country": a.stock.profile.country,
            "Sector": a.stock.profile.sector,
            "Market cap": f"{a.stock.metrics.market_cap / 1e9:,.1f}B {a.stock.profile.currency}"
            if a.stock.metrics.market_cap
            else "n/a",
            "Score": a.card.overall,
            "Verdict": a.card.verdict,
            "Data coverage": f"{a.card.confidence:.0%}",
        }
        for key in COMPONENTS:
            row[COMPONENT_LABELS[key]] = a.components[key].score
        rows.append(row)
    frame = pd.DataFrame(rows)
    column_config = {"Score": score_column("Overall")}
    column_config.update({COMPONENT_LABELS[k]: score_column(COMPONENT_LABELS[k]) for k in COMPONENTS})
    st.dataframe(frame, hide_index=True, width="stretch", column_config=column_config)
    st.plotly_chart(charts.ranking_bar(results), width="stretch")


def detail_tab(analysis: StockAnalysis) -> None:
    stock, card = analysis.stock, analysis.card
    m = stock.metrics
    st.subheader(f"{stock.profile.name} ({stock.ticker})")
    st.caption(
        f"{stock.profile.sector} · {stock.profile.industry} · {stock.profile.country} · prices in {stock.profile.currency}"
    )

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Overall score", f"{card.overall:.0f}/100" if card.overall is not None else "n/a")
    c2.metric("Verdict", card.verdict)
    c3.metric("Price", f"{m.price:,.2f} {stock.profile.currency}" if m.price else "n/a")
    c4.metric("Data coverage", f"{card.confidence:.0%}")

    left, right = st.columns([3, 2])
    with left:
        st.plotly_chart(charts.component_bars(analysis), width="stretch")
    with right:
        st.markdown("**Key takeaways**")
        for key in COMPONENTS:
            if card.weights.get(key, 0) > 0:
                comp = card.components[key]
                st.markdown(f"- **{comp.name}** {score_badge(comp.score)}  \n  {comp.summary}")

    graham_details = analysis.components["graham"].details
    with st.expander("Benjamin Graham — defensive investor checklist", expanded=True):
        cols = st.columns(len(graham_details["criteria"]))
        for col, (name, ok) in zip(cols, graham_details["criteria"].items(), strict=True):
            col.markdown(f"{'✅' if ok else '⚪' if ok is None else '❌'}  \n**{name}**")
        val = graham_details["valuation"]
        g1, g2, g3 = st.columns(3)
        g1.metric(
            "Graham Number",
            f"{val.graham_number:,.2f}" if val.graham_number else "n/a",
            f"{val.margin_of_safety_number:+.0%} margin" if val.margin_of_safety_number is not None else None,
        )
        g2.metric(
            "Graham formula value",
            f"{val.intrinsic_value:,.2f}" if val.intrinsic_value else "n/a",
            f"{val.margin_of_safety_formula:+.0%} margin" if val.margin_of_safety_formula is not None else None,
        )
        g3.metric("Bond yield used (Y)", f"{val.bond_yield_used:.2%}")

    for key in COMPONENTS:
        comp = analysis.components[key]
        with st.expander(f"{comp.name} — {score_badge(comp.score)}"):
            st.write(comp.summary)
            st.dataframe(signals_frame(comp), hide_index=True, width="stretch", column_config={"Score": score_column()})
            if key == "peers" and "table" in comp.details:
                st.markdown("**Competitor comparison**")
                st.dataframe(comp.details["table"], hide_index=True, width="stretch")
            if key == "dividends":
                fig = charts.dividend_history(analysis)
                if fig:
                    st.plotly_chart(fig, width="stretch")
            if key == "fundamentals" and comp.details.get("piotroski"):
                f = comp.details["piotroski"]
                st.markdown("**Piotroski F-Score tests**")
                st.write(" · ".join(f"{'✅' if v else '⚪' if v is None else '❌'} {k}" for k, v in f.tests.items()))

    macro = analysis.macro
    with st.expander("Market context"):
        a, b, c, d = st.columns(4)
        a.metric("Policy rate", f"{macro.policy_rate:.2%}")
        b.metric("10y government yield", f"{macro.long_term_yield:.2%}")
        c.metric("Real rate", f"{macro.real_rate:.2%}")
        d.metric(
            f"{macro.currency} vs USD (6m)",
            f"{macro.fx_change_6m:+.1%}" if macro.fx_change_6m is not None else "n/a",
            help="Positive = local currency weakened against the US dollar.",
        )
        st.caption(
            f"Benchmark {macro.benchmark}. "
            + " · ".join(f"{name.replace('_', ' ')}: {src} ({macro.as_of[name]:%Y-%m-%d})" for name, src in macro.sources.items())
        )

    if stock.profile.summary:
        with st.expander("Business description"):
            st.write(stock.profile.summary)


def chart_tab(analysis: StockAnalysis) -> None:
    st.subheader(f"Chart analysis — {analysis.stock.ticker}")
    c1, c2 = st.columns([1, 3])
    years = c1.select_slider("Window (years)", options=[0.5, 1.0, 2.0, 3.0, 5.0], value=2.0)
    show = c2.checkbox("Show 12-month Monte Carlo projection", value=True)
    st.plotly_chart(charts.price_chart(analysis, show, years), width="stretch")

    growth = analysis.components["growth"]
    proj = growth.details.get("projection")
    if proj:
        a, b, c, d = st.columns(4)
        a.metric("Pessimistic (P10)", f"{proj.p10:,.2f}", f"{proj.p10 / proj.last_price - 1:+.1%}")
        b.metric("Median (P50)", f"{proj.p50:,.2f}", f"{proj.p50 / proj.last_price - 1:+.1%}")
        c.metric("Optimistic (P90)", f"{proj.p90:,.2f}", f"{proj.p90 / proj.last_price - 1:+.1%}")
        d.metric("Probability of gain", f"{proj.prob_gain:.0%}")
        st.caption(
            "Projection: 2,000 geometric-Brownian-motion paths using 3 years of daily volatility and a "
            "drift shrunk 50% towards zero. Past performance does not guarantee future results."
        )
    st.dataframe(signals_frame(growth), hide_index=True, width="stretch", column_config={"Score": score_column()})
    st.dataframe(
        signals_frame(analysis.components["technical"]), hide_index=True, width="stretch", column_config={"Score": score_column()}
    )


def news_tab(analysis: StockAnalysis) -> None:
    comp = analysis.components["news"]
    st.subheader(f"News impact — {analysis.stock.profile.name}")
    st.write(comp.summary)
    items = comp.details.get("items", [])
    if not items:
        st.info("No recent news was found for this company.")
        return
    frame = pd.DataFrame(
        [
            {
                "Published": n.item.published.strftime("%Y-%m-%d") if n.item.published else "",
                "Headline": n.item.title,
                "Publisher": n.item.publisher,
                "Event type": n.category,
                "Sentiment": f"{n.sentiment:+.2f} ({n.label})",
                "Market impact": n.impact_level,
                "Link": n.item.url or None,
            }
            for n in items
        ]
    )
    st.dataframe(
        frame,
        hide_index=True,
        width="stretch",
        column_config={"Link": st.column_config.LinkColumn("Link", display_text="Open")},
    )
    by_category = (
        pd.DataFrame([{"Event type": n.category, "Impact": n.impact} for n in items]).groupby("Event type")["Impact"].sum()
    )
    st.markdown("**Net weighted impact by event type** (positive = supportive news flow)")
    st.bar_chart(by_category, color=charts.BLUE, horizontal=True)


def methodology_tab() -> None:
    st.markdown(
        """
### How StockEval scores a stock

Each stock is evaluated by eight independent modules. Every module produces a set of signals
scored 0–100; the module score is their weighted mean. The **investment objective** then
decides how much each module counts:

| Module | Short-term | Long-term | Dividends | Chart |
|---|---|---|---|---|
"""
        + "\n".join(
            f"| {COMPONENT_LABELS[k]} | "
            + " | ".join(
                f"{PROFILES[o][k]:.0f}%"
                for o in (Objective.SHORT_TERM, Objective.LONG_TERM, Objective.DIVIDENDS, Objective.CHART)
            )
            + " |"
            for k in COMPONENTS
        )
        + """

**Fundamentals** — profitability (ROE, ROA, margins), balance-sheet strength (debt/equity, current
ratio, net cash), cash generation (free-cash-flow yield), growth and valuation multiples
(P/E, forward P/E, EV/EBITDA, PEG), plus the **Piotroski F-Score** and **Altman Z-Score**.

**Graham value** — the seven criteria for the defensive investor from *The Intelligent Investor*
(size, financial condition, earnings stability, dividend record, earnings growth, P/E ≤ 15,
P/B ≤ 1.5 or P/E × P/B ≤ 22.5), the **Graham Number** √(22.5 × EPS × BVPS) and the revised
**Graham formula** V = EPS × (8.5 + 2g) × 4.4 / Y, where Y is the local 10-year yield plus a
1 pp credit spread.

**Dividends** — yield and its spread over the local 10-year bond, payout ratio, free-cash-flow
coverage, dividend growth, payment history and **Décio Bazin's** fair price.

**Technical momentum** — moving averages (50/200), RSI, MACD, 1/3/12-month returns, relative
strength versus the local index, volume confirmation.

**Growth potential** — log-linear trend regression of the price history (growth rate and R²),
deviation from trend, CAGR, volatility, drawdown and a 12-month **Monte Carlo** projection.

**Peer comparison** — percentile ranking against same-sector competitors (same country first).

**Macro environment** — real interest rates weighted by sector rate sensitivity, earnings yield
versus the 10-year bond (equity risk premium), currency trend weighted by sector FX exposure,
market regime of the local index and inflation.

**News sentiment** — headlines from Yahoo Finance and Google News scored with VADER extended
by a finance lexicon, weighted by event type (earnings, guidance, M&A, legal...) and recency
(7-day half-life).

When data for a module is missing its weight is redistributed; *data coverage* shows how
complete the inputs were.
"""
    )


# ----------------------------------------------------------------------------- main


def main() -> None:
    source, tickers, settings, run = sidebar()

    st.title("StockEval")
    st.caption("Independent, objective-driven stock evaluation — fundamentals, Graham value, dividends, charts, macro and news.")

    if run:
        engine = get_engine(source)
        with st.spinner(f"Analyzing {len(tickers)} stock(s) and their competitors..."):
            results, errors = engine.analyze(tickers, settings)
        st.session_state["results"] = results
        st.session_state["errors"] = errors
        st.session_state["source"] = source

    results: list[StockAnalysis] | None = st.session_state.get("results")
    errors = st.session_state.get("errors", [])
    if errors and results == [] and st.session_state.get("source") == "live":
        st.error(
            "No market data could be downloaded. Yahoo Finance sometimes rate-limits or blocks requests, "
            "especially from cloud servers. Try again in a few minutes, or switch the data source to "
            "**Demo** to explore the app with simulated data.",
            icon="📡",
        )
        with st.expander("Details"):
            for error in errors:
                st.write(error)
    else:
        for error in errors:
            st.warning(error)

    if not results:
        st.info("Choose an objective and some stocks in the sidebar, then press **Run analysis**.")
        methodology_tab()
        st.caption(DISCLAIMER)
        return

    if any(a.stock.is_synthetic for a in results):
        st.warning("Demo mode: every figure below is **simulated** and does not describe the real company.", icon="🧪")

    tabs = st.tabs(["🏆 Ranking", "🔍 Stock detail", "📊 Chart analysis", "📰 News", "📘 Methodology"])
    with tabs[0]:
        ranking_tab(results)
    with tabs[1]:
        choice = st.selectbox("Stock", [a.stock.ticker for a in results], key="detail_choice")
        detail_tab(next(a for a in results if a.stock.ticker == choice))
    with tabs[2]:
        ticker = st.selectbox("Stock", [a.stock.ticker for a in results], key="chart_choice")
        chart_tab(next(a for a in results if a.stock.ticker == ticker))
    with tabs[3]:
        ticker = st.selectbox("Stock", [a.stock.ticker for a in results], key="news_choice")
        news_tab(next(a for a in results if a.stock.ticker == ticker))
    with tabs[4]:
        methodology_tab()
    st.caption(DISCLAIMER)


if __name__ == "__main__":
    main()
