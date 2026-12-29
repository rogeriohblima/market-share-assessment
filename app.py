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
from stockeval.i18n import LANGUAGES, METHODOLOGY, TABLE_HEADER, bound, get_language, set_language, t, tr
from stockeval.models import Objective
from stockeval.ui import charts

DISCLAIMER = (
    "StockEval is an educational tool. Scores are produced by transparent heuristics on public "
    "data and are **not investment advice**. Always do your own research."
)


def init_language() -> None:
    """Language from the sidebar choice, else the ?lang= link parameter, else the browser locale."""
    if "lang" not in st.session_state:
        requested = st.query_params.get("lang")
        if requested not in LANGUAGES:
            locale = (getattr(st.context, "locale", None) or "").lower()
            requested = "pt" if locale.startswith("pt") else "en"
        st.session_state["lang"] = requested
    set_language(st.session_state["lang"])


def _language_changed() -> None:
    st.query_params["lang"] = st.session_state["lang"]


def keyed(widget, label: str, *args, name: str, default, **kwargs):
    """Create a widget whose value survives a language switch.

    Streamlit remembers option widgets by their displayed (translated) text, so each language
    gets its own widget key, seeded from a language-neutral store of the user's choices.
    """
    store = st.session_state.setdefault("_choices", {})
    key = f"{name}:{get_language()}"
    if key not in st.session_state:
        st.session_state[key] = store.get(name, default)
    if getattr(widget, "__name__", "") == "multiselect":
        kwargs.setdefault("placeholder", t("Choose options"))
    value = widget(label, *args, key=key, **kwargs)
    store[name] = value
    return value


@st.cache_data(ttl=6 * 3600, show_spinner=False)
def current_rates(source: str, country: str) -> macro_live.ResolvedRates:
    live = macro_live.fetch_country(country) if source == "live" else None
    return macro_live.resolve(country, live)


@st.cache_data(ttl=6 * 3600, show_spinner=False)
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
    st.sidebar.selectbox(
        "🌐 Language / Idioma", list(LANGUAGES), format_func=LANGUAGES.get, key="lang", on_change=_language_changed
    )
    source = keyed(
        st.sidebar.radio,
        t("Data source"),
        ["live", "demo"],
        name="source",
        default="live",
        format_func=bound(
            lambda s: t("Live — Yahoo Finance & Google News") if s == "live" else t("Demo — synthetic offline data")
        ),
        help=t("Demo mode generates deterministic simulated data so the app works without internet access."),
    )

    objective = keyed(
        st.sidebar.selectbox,
        t("Investment objective"),
        list(Objective),
        name="objective",
        default=Objective.LONG_TERM,
        format_func=bound(lambda o: tr(o.label)),
        help=t("The objective sets how much each analysis contributes to the final score."),
    )

    st.sidebar.subheader(t("Stock selection"))
    countries = keyed(
        st.sidebar.multiselect,
        t("Countries"),
        list(config.UNIVERSE),
        name="countries",
        default=["United States"],
        format_func=bound(tr),
    )
    mode = keyed(
        st.sidebar.radio,
        t("Select"),
        list(config.SELECTION_MODES),
        name="mode",
        default="largest",
        format_func=bound(lambda m: tr(config.SELECTION_MODES[m])),
        help=t("Size is ranked by market capitalization, converted to US dollars."),
    )
    sectors: list[str] = []
    top_n, per_sector = 10, 2
    if mode == "largest":
        top_n = keyed(st.sidebar.slider, t("Number of companies"), 3, 30, name="top_n", default=10)
    elif mode == "sector":
        sectors = keyed(
            st.sidebar.multiselect,
            t("Sectors"),
            list(config.SECTORS),
            name="sectors_sector",
            default=["Financial Services"],
            format_func=bound(tr),
        )
        top_n = keyed(
            st.sidebar.slider,
            t("Up to"),
            1,
            30,
            name="up_to",
            default=10,
            help=t("Largest companies of the chosen sectors first."),
        )
    elif mode == "sector_leaders":
        per_sector = keyed(st.sidebar.slider, t("Companies per sector"), 1, 5, name="per_sector", default=1)
        sectors = keyed(
            st.sidebar.multiselect,
            t("Only these sectors (optional)"),
            list(config.SECTORS),
            name="sectors_leaders",
            default=[],
            format_func=bound(tr),
        )
    else:
        sectors = keyed(
            st.sidebar.multiselect, t("Sectors"), list(config.SECTORS), name="sectors_manual", default=[], format_func=bound(tr)
        )

    live_caps: dict[str, float] | None = None
    if source == "live" and mode != "manual":
        if keyed(
            st.sidebar.checkbox,
            t("Rank by current market cap"),
            name="live_caps",
            default=True,
            help=t("Off: use reference market caps from {date} (faster).", date=config.MARKET_CAP_REFERENCE_DATE),
        ):
            with st.spinner(t("Ranking companies by current market cap...")):
                live_caps = current_market_caps(tuple(config.filter_universe(countries, sectors)))

    names = {t: n for t, n, _s, _c in config.all_universe_entries()}
    pool = config.select_stocks("manual", countries, sectors, live_caps=live_caps)
    if mode == "manual":
        picks = pool[:5]
    else:
        picks = config.select_stocks(mode, countries, sectors, top_n, per_sector, live_caps)
        if mode == "sector":
            picks = picks[:top_n]
    tickers = keyed(
        st.sidebar.multiselect,
        t("Stocks"),
        pool,
        name=f"stocks_{mode}_{countries}_{sectors}_{top_n}_{per_sector}_{bool(live_caps)}",
        default=picks,
        format_func=bound(lambda t: f"{t.removesuffix('.SA')} — {names.get(t, t)}"),
        help=t("Pre-filled from the selection above; add or remove stocks freely."),
    )
    custom = keyed(
        st.sidebar.text_input,
        t("Other tickers (comma separated)"),
        name="custom",
        default="",
        placeholder=t("e.g. NFLX, PETR3, BBDC3, ASML.AS"),
        help=t("Yahoo Finance symbols. Brazilian B3 tickers work without the .SA suffix."),
    )
    extra = [config.normalize_ticker(t) for t in custom.split(",") if t.strip()]
    selected = list(dict.fromkeys(tickers + extra))

    with st.sidebar.expander(t("Score weights")):
        st.caption(t("Defaults for **{objective}**. Weights are normalized automatically.", objective=tr(objective.label)))
        profile = PROFILES[objective]
        weights = {
            key: keyed(
                st.slider, tr(COMPONENT_LABELS[key]), 0, 60, step=5, name=f"w_{objective.value}_{key}", default=int(profile[key])
            )
            for key in COMPONENTS
        }

    selected_countries = sorted({config.country_for_ticker(t) for t in selected}) or countries
    overrides: dict[str, dict] = {}
    with st.sidebar.expander(t("Macro assumptions")):
        st.caption(
            t(
                "Current values: official live sources where available (FRED, Banco Central do Brasil, ECB, "
                "Bank of Canada), otherwise reference figures reviewed on {date}. "
                "The newer observation wins. Edit any value to override it.",
                date=config.MACRO_REFERENCE_DATE,
            )
        )
        labels = {"policy_rate": t("Policy %"), "long_term_yield": t("10y %"), "inflation": t("CPI %")}
        short = {"policy_rate": t("Policy"), "long_term_yield": t("10y"), "inflation": t("CPI")}
        for country in selected_countries:
            with st.spinner(t("Fetching current interest rates and inflation...")):
                current = current_rates(source, country)
            st.markdown(f"**{tr(country)}** ({config.COUNTRIES[country].currency})")
            changed = {}
            for col, name in zip(st.columns(3), labels, strict=True):
                default = round(current.values[name] * 100, 3)
                value = keyed(
                    col.number_input, labels[name], name=f"{name}_{country}_{default}", default=default, step=0.05, format="%.2f"
                )
                if abs(value - default) > 1e-9:
                    changed[name] = value / 100
            st.caption(" · ".join(f"{short[n]}: {tr(current.sources[n])}, {current.as_of[n]:%Y-%m-%d}" for n in labels))
            if changed:
                overrides[country] = changed

    with st.sidebar.expander(t("Advanced")):
        bazin = keyed(st.number_input, t("Bazin required dividend yield %"), 2.0, 15.0, step=0.5, name="bazin", default=6.0) / 100
        peer_count = keyed(st.slider, t("Competitors per stock"), 0, 8, name="peer_count", default=5)
        include_news = keyed(st.checkbox, t("Fetch and analyze news"), name="include_news", default=True)

    run = st.sidebar.button(t("Run analysis"), type="primary", width="stretch", disabled=not selected, key="run")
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
        return f"⚪ {tr('n/a')}"
    icon = "🟢" if score >= 60 else "🟡" if score >= 45 else "🟠" if score >= 30 else "🔴"
    return f"{icon} {score:.0f} — {tr(verdict(score))}"


def signals_frame(component) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                t("Signal"): tr(s.name),
                t("Value"): tr(s.value),
                t("Score"): None if s.score is None else round(s.score),
                t("Why it matters"): tr(s.comment),
            }
            for s in component.signals
        ]
    )


def score_column(label: str | None = None):
    return st.column_config.ProgressColumn(label or t("Score"), min_value=0, max_value=100, format="%d")


def score_columns() -> dict:
    return {t("Score"): score_column()}


def tr_num(value: float) -> str:
    return tr(f"{value:g}") if value % 1 else f"{value:.0f}"


def money(value: float | None, digits: int = 2) -> str:
    return tr(f"{value:,.{digits}f}") if value else tr("n/a")


def percent(value: float | None, fmt: str = ".2%") -> str:
    return tr(format(value, fmt)) if value is not None else tr("n/a")


# ----------------------------------------------------------------------------- tabs


def ranking_tab(results: list[StockAnalysis]) -> None:
    objective = results[0].card.objective
    st.subheader(t("Ranking for {objective}", objective=tr(objective.label).lower()))
    rows = []
    for a in results:
        cap = a.stock.metrics.market_cap
        row = {
            t("Ticker"): a.stock.ticker,
            t("Company"): a.stock.profile.name,
            t("Country"): tr(a.stock.profile.country),
            t("Sector"): tr(a.stock.profile.sector),
            t("Market cap"): tr(f"{cap / 1e9:,.1f}B {a.stock.profile.currency}") if cap else tr("n/a"),
            t("Score"): a.card.overall,
            t("Verdict"): tr(a.card.verdict),
            t("Data coverage"): f"{a.card.confidence:.0%}",
        }
        for key in COMPONENTS:
            row[tr(COMPONENT_LABELS[key])] = a.components[key].score
        rows.append(row)
    frame = pd.DataFrame(rows)
    column_config = {t("Score"): score_column(t("Overall"))}
    column_config.update({tr(COMPONENT_LABELS[k]): score_column(tr(COMPONENT_LABELS[k])) for k in COMPONENTS})
    st.dataframe(frame, hide_index=True, width="stretch", column_config=column_config)
    st.plotly_chart(charts.ranking_bar(results), width="stretch")


def detail_tab(analysis: StockAnalysis) -> None:
    stock, card = analysis.stock, analysis.card
    m = stock.metrics
    st.subheader(f"{stock.profile.name} ({stock.ticker})")
    st.caption(
        f"{tr(stock.profile.sector)} · {tr(stock.profile.industry)} · {tr(stock.profile.country)} · "
        + t("prices in {currency}", currency=stock.profile.currency)
    )

    c1, c2, c3, c4 = st.columns(4)
    c1.metric(t("Overall score"), f"{card.overall:.0f}/100" if card.overall is not None else tr("n/a"))
    c2.metric(t("Verdict"), tr(card.verdict))
    c3.metric(t("Price"), f"{money(m.price)} {stock.profile.currency}" if m.price else tr("n/a"))
    c4.metric(t("Data coverage"), f"{card.confidence:.0%}")

    left, right = st.columns([3, 2])
    with left:
        st.plotly_chart(charts.component_bars(analysis), width="stretch")
    with right:
        st.markdown(f"**{t('Key takeaways')}**")
        for key in COMPONENTS:
            if card.weights.get(key, 0) > 0:
                comp = card.components[key]
                st.markdown(f"- **{tr(comp.name)}** {score_badge(comp.score)}  \n  {tr(comp.summary)}")

    graham_details = analysis.components["graham"].details
    with st.expander(t("Benjamin Graham — defensive investor checklist"), expanded=True):
        cols = st.columns(len(graham_details["criteria"]))
        for col, (name, ok) in zip(cols, graham_details["criteria"].items(), strict=True):
            col.markdown(f"{'✅' if ok else '⚪' if ok is None else '❌'}  \n**{tr(name)}**")
        val = graham_details["valuation"]
        g1, g2, g3 = st.columns(3)
        margin = lambda v: t("{value} margin", value=f"{v:+.0%}") if v is not None else None  # noqa: E731
        g1.metric(t("Graham Number"), money(val.graham_number), margin(val.margin_of_safety_number))
        g2.metric(t("Graham formula value"), money(val.intrinsic_value), margin(val.margin_of_safety_formula))
        g3.metric(t("Bond yield used (Y)"), percent(val.bond_yield_used))

    for key in COMPONENTS:
        comp = analysis.components[key]
        with st.expander(f"{tr(comp.name)} — {score_badge(comp.score)}"):
            st.write(tr(comp.summary))
            st.dataframe(signals_frame(comp), hide_index=True, width="stretch", column_config=score_columns())
            if key == "peers" and "table" in comp.details:
                st.markdown(f"**{t('Competitor comparison')}**")
                table = comp.details["table"].copy()
                table["Country"] = table["Country"].map(tr)
                table.columns = [t(c) if c in ("Ticker", "Company", "Country") else tr(c) for c in table.columns]
                st.dataframe(table, hide_index=True, width="stretch")
            if key == "dividends":
                fig = charts.dividend_history(analysis)
                if fig:
                    st.plotly_chart(fig, width="stretch")
            if key == "fundamentals" and comp.details.get("piotroski"):
                f = comp.details["piotroski"]
                st.markdown(f"**{t('Piotroski F-Score tests')}**")
                st.write(" · ".join(f"{'✅' if v else '⚪' if v is None else '❌'} {tr(k)}" for k, v in f.tests.items()))

    macro = analysis.macro
    with st.expander(t("Market context")):
        a, b, c, d = st.columns(4)
        a.metric(t("Policy rate"), percent(macro.policy_rate))
        b.metric(t("10y government yield"), percent(macro.long_term_yield))
        c.metric(t("Real rate"), percent(macro.real_rate))
        d.metric(
            t("{currency} vs USD (6m)", currency=macro.currency),
            percent(macro.fx_change_6m, "+.1%"),
            help=t("Positive = local currency weakened against the US dollar."),
        )
        st.caption(
            t("Benchmark {index}.", index=macro.benchmark)
            + " "
            + " · ".join(
                f"{t(name.replace('_', ' '))}: {tr(src)} ({macro.as_of[name]:%Y-%m-%d})" for name, src in macro.sources.items()
            )
        )

    if stock.profile.summary:
        with st.expander(t("Business description")):
            st.write(stock.profile.summary)


def chart_tab(analysis: StockAnalysis) -> None:
    st.subheader(t("Chart analysis — {ticker}", ticker=analysis.stock.ticker))
    c1, c2 = st.columns([1, 3])
    with c1:
        years = keyed(
            st.select_slider,
            t("Window (years)"),
            options=[0.5, 1.0, 2.0, 3.0, 5.0],
            name="window",
            default=2.0,
            format_func=bound(tr_num),
        )
    with c2:
        show = keyed(st.checkbox, t("Show 12-month Monte Carlo projection"), name="show_projection", default=True)
    st.plotly_chart(charts.price_chart(analysis, show, years), width="stretch")

    growth = analysis.components["growth"]
    proj = growth.details.get("projection")
    if proj:
        a, b, c, d = st.columns(4)
        for col, label, value in (
            (a, "Pessimistic (P10)", proj.p10),
            (b, "Median (P50)", proj.p50),
            (c, "Optimistic (P90)", proj.p90),
        ):
            col.metric(t(label), money(value), percent(value / proj.last_price - 1, "+.1%"))
        d.metric(t("Probability of gain"), f"{proj.prob_gain:.0%}")
        st.caption(
            t(
                "Projection: 2,000 geometric-Brownian-motion paths using 3 years of daily volatility and a "
                "drift shrunk 50% towards zero. Past performance does not guarantee future results."
            )
        )
    st.dataframe(signals_frame(growth), hide_index=True, width="stretch", column_config=score_columns())
    st.dataframe(signals_frame(analysis.components["technical"]), hide_index=True, width="stretch", column_config=score_columns())


def news_tab(analysis: StockAnalysis) -> None:
    comp = analysis.components["news"]
    st.subheader(t("News impact — {name}", name=analysis.stock.profile.name))
    st.write(tr(comp.summary))
    items = comp.details.get("items", [])
    if not items:
        st.info(t("No recent news was found for this company."))
        return
    frame = pd.DataFrame(
        [
            {
                t("Published"): n.item.published.strftime("%Y-%m-%d") if n.item.published else "",
                t("Headline"): n.item.title,
                t("Publisher"): n.item.publisher,
                t("Event type"): tr(n.category),
                t("Sentiment"): tr(f"{n.sentiment:+.2f}") + f" ({tr(n.label)})",
                t("Market impact"): tr(n.impact_level),
                t("Link"): n.item.url or None,
            }
            for n in items
        ]
    )
    st.dataframe(
        frame,
        hide_index=True,
        width="stretch",
        column_config={t("Link"): st.column_config.LinkColumn(t("Link"), display_text=t("Open"))},
    )
    by_category = pd.DataFrame([{"type": tr(n.category), "impact": n.impact} for n in items]).groupby("type")["impact"].sum()
    by_category.index.name, by_category.name = t("Event type"), t("Impact")
    st.markdown(t("**Net weighted impact by event type** (positive = supportive news flow)"))
    st.bar_chart(by_category, color=charts.BLUE, horizontal=True)


def methodology_tab() -> None:
    lang = get_language()
    header = TABLE_HEADER[lang]
    rows = [
        f"| {tr(COMPONENT_LABELS[k])} | "
        + " | ".join(
            f"{PROFILES[o][k]:.0f}%" for o in (Objective.SHORT_TERM, Objective.LONG_TERM, Objective.DIVIDENDS, Objective.CHART)
        )
        + " |"
        for k in COMPONENTS
    ]
    table = "\n".join(["| " + " | ".join(header) + " |", "|---" * len(header) + "|", *rows])
    st.markdown(METHODOLOGY[lang].format(table=table))


# ----------------------------------------------------------------------------- main


def main() -> None:
    init_language()
    st.set_page_config(page_title=t("StockEval — Independent Stock Analysis"), page_icon="📈", layout="wide")
    source, tickers, settings, run = sidebar()

    st.title("StockEval")
    st.caption(
        t("Independent, objective-driven stock evaluation — fundamentals, Graham value, dividends, charts, macro and news.")
    )

    if run:
        engine = get_engine(source)
        with st.spinner(t("Analyzing {n} stock(s) and their competitors...", n=len(tickers))):
            results, errors = engine.analyze(tickers, settings)
        st.session_state["results"] = results
        st.session_state["errors"] = errors
        st.session_state["source"] = source

    results: list[StockAnalysis] | None = st.session_state.get("results")
    errors = st.session_state.get("errors", [])
    if errors and results == [] and st.session_state.get("source") == "live":
        st.error(
            t(
                "No market data could be downloaded. Yahoo Finance sometimes rate-limits or blocks requests, "
                "especially from cloud servers. Try again in a few minutes, or switch the data source to "
                "**Demo** to explore the app with simulated data."
            ),
            icon="📡",
        )
        with st.expander(t("Details")):
            for error in errors:
                st.write(tr(error))
    else:
        for error in errors:
            st.warning(tr(error))

    if not results:
        st.info(t("Choose an objective and some stocks in the sidebar, then press **Run analysis**."))
        methodology_tab()
        st.caption(t(DISCLAIMER))
        return

    if any(a.stock.is_synthetic for a in results):
        st.warning(t("Demo mode: every figure below is **simulated** and does not describe the real company."), icon="🧪")

    tabs = st.tabs([t("🏆 Ranking"), t("🔍 Stock detail"), t("📊 Chart analysis"), t("📰 News"), t("📘 Methodology")])
    tickers_done = [a.stock.ticker for a in results]
    with tabs[0]:
        ranking_tab(results)
    with tabs[1]:
        choice = st.selectbox(t("Stock"), tickers_done, key="detail_choice")
        detail_tab(next(a for a in results if a.stock.ticker == choice))
    with tabs[2]:
        ticker = st.selectbox(t("Stock"), tickers_done, key="chart_choice")
        chart_tab(next(a for a in results if a.stock.ticker == ticker))
    with tabs[3]:
        ticker = st.selectbox(t("Stock"), tickers_done, key="news_choice")
        news_tab(next(a for a in results if a.stock.ticker == ticker))
    with tabs[4]:
        methodology_tab()
    st.caption(t(DISCLAIMER))


if __name__ == "__main__":
    main()
