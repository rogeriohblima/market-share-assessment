"""Plotly figure builders. Colors follow a validated, colorblind-safe palette."""

from __future__ import annotations

import plotly.graph_objects as go
from plotly.subplots import make_subplots

from stockeval.analysis import technical
from stockeval.analysis.scoring import COMPONENT_LABELS
from stockeval.engine import StockAnalysis
from stockeval.i18n import get_language, t, tr

# Categorical slots (fixed order) and chart chrome.
BLUE, ORANGE, AQUA, VIOLET = "#257de0", "#f47230", "#00b894", "#6a4ce2"
GOOD, WARNING, SERIOUS, CRITICAL = "#0aac23", "#fbb315", "#f18a59", "#dc3c3d"
GRID, AXIS, INK, INK_2 = "#e7e7e7", "#c2c2c2", "#191919", "#666666"
UP, DOWN = "#0aac23", "#dc3c3d"


def score_color(score: float | None) -> str:
    if score is None:
        return AXIS
    if score >= 60:
        return GOOD
    if score >= 45:
        return WARNING
    if score >= 30:
        return SERIOUS
    return CRITICAL


def _layout(fig: go.Figure, height: int, title: str | None = None) -> go.Figure:
    fig.update_layout(
        height=height,
        title=dict(text=title, font=dict(size=15, color=INK), x=0, xanchor="left") if title else None,
        margin=dict(l=10, r=10, t=40 if title else 10, b=10),
        plot_bgcolor="#ffffff",
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(family="system-ui, -apple-system, Segoe UI, sans-serif", color=INK_2, size=12),
        hoverlabel=dict(bgcolor="#ffffff", font_color=INK, bordercolor=AXIS),
        legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="left", x=0),
        bargap=0.35,
        separators=",." if get_language() == "pt" else ".,",
    )
    fig.update_xaxes(showgrid=False, linecolor=AXIS, ticks="outside", tickcolor=AXIS)
    fig.update_yaxes(gridcolor=GRID, zeroline=False, linecolor=AXIS)
    return fig


def ranking_bar(analyses: list[StockAnalysis]) -> go.Figure:
    rows = [a for a in analyses if a.card.overall is not None][::-1]
    fig = go.Figure(
        go.Bar(
            x=[a.card.overall for a in rows],
            y=[a.stock.ticker for a in rows],
            orientation="h",
            marker=dict(color=BLUE, cornerradius=4),
            text=[f"{a.card.overall:.0f} · {tr(a.card.verdict)}" for a in rows],
            textposition="outside",
            textfont=dict(color=INK),
            customdata=[a.stock.profile.name for a in rows],
            hovertemplate="<b>%{y}</b> %{customdata}<br>" + t("Score") + " %{x:.1f}<extra></extra>",
        )
    )
    fig.update_xaxes(range=[0, 115], title=t("Overall score (0-100)"), showgrid=True, gridcolor=GRID)
    return _layout(fig, max(220, 48 * len(rows) + 60))


def component_bars(analysis: StockAnalysis) -> go.Figure:
    card = analysis.card
    keys = [k for k in COMPONENT_LABELS if card.weights.get(k, 0) > 0]
    scores = [card.components[k].score for k in keys]
    labels = [f"{tr(COMPONENT_LABELS[k])} ({card.weights[k]:.0f}%)" for k in keys][::-1]
    values = [s if s is not None else 0 for s in scores][::-1]
    colors = [score_color(s) for s in scores][::-1]
    text = [f"{s:.0f}" if s is not None else t("no data") for s in scores][::-1]
    fig = go.Figure(
        go.Bar(
            x=values,
            y=labels,
            orientation="h",
            marker=dict(color=colors, cornerradius=4),
            text=text,
            textposition="outside",
            textfont=dict(color=INK),
            hovertemplate="%{y}<br>" + t("Score") + " %{x:.1f}<extra></extra>",
        )
    )
    fig.add_vline(x=50, line=dict(color=AXIS, width=1))
    fig.update_xaxes(range=[0, 110], title=t("Component score (weight in objective)"))
    return _layout(fig, 50 * len(keys) + 70)


def price_chart(analysis: StockAnalysis, show_projection: bool = True, years: float = 2.0) -> go.Figure:
    prices = analysis.stock.prices
    close = prices["Close"]
    window = int(years * technical.TRADING_DAYS)
    view = prices.iloc[-window:]
    s50 = technical.sma(close, 50).iloc[-window:]
    s200 = technical.sma(close, 200).iloc[-window:]
    bands = technical.bollinger(close).iloc[-window:]
    rsi = technical.rsi(close).iloc[-window:]
    macd = technical.macd(close).iloc[-window:]

    fig = make_subplots(
        rows=4,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.03,
        row_heights=[0.55, 0.12, 0.16, 0.17],
        subplot_titles=(t("Price"), t("Volume"), tr("RSI (14)"), "MACD (12, 26, 9)"),
    )
    fig.add_trace(
        go.Candlestick(
            x=view.index,
            open=view["Open"],
            high=view["High"],
            low=view["Low"],
            close=view["Close"],
            name=t("Price"),
            increasing_line_color=UP,
            decreasing_line_color=DOWN,
            increasing_line_width=1,
            decreasing_line_width=1,
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=bands.index,
            y=bands["upper"],
            line=dict(color=AXIS, width=1),
            name=t("Bollinger bands"),
            legendgroup="bb",
            hoverinfo="skip",
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=bands.index,
            y=bands["lower"],
            line=dict(color=AXIS, width=1),
            fill="tonexty",
            fillcolor="rgba(194,194,194,0.12)",
            showlegend=False,
            legendgroup="bb",
            hoverinfo="skip",
        ),
        row=1,
        col=1,
    )
    fig.add_trace(go.Scatter(x=s50.index, y=s50, line=dict(color=BLUE, width=2), name="SMA 50"), row=1, col=1)
    fig.add_trace(go.Scatter(x=s200.index, y=s200, line=dict(color=ORANGE, width=2), name="SMA 200"), row=1, col=1)

    growth = analysis.components["growth"].details
    trend = growth.get("trend")
    if trend is not None:
        fitted = trend.fitted.iloc[-window:]
        fig.add_trace(
            go.Scatter(
                x=fitted.index,
                y=fitted,
                line=dict(color=VIOLET, width=2, dash="dot"),
                name=t("Log trend ({growth}/yr)", growth=tr(f"{trend.annual_growth:+.1%}")),
            ),
            row=1,
            col=1,
        )
    projection = growth.get("projection")
    if show_projection and projection is not None:
        q = projection.paths_quantiles
        fig.add_trace(
            go.Scatter(
                x=q.index,
                y=q["p90"],
                line=dict(color=AQUA, width=1),
                name=t("Projection 10-90%"),
                legendgroup="proj",
                hovertemplate="P90 %{y:.2f}<extra></extra>",
            ),
            row=1,
            col=1,
        )
        fig.add_trace(
            go.Scatter(
                x=q.index,
                y=q["p10"],
                line=dict(color=AQUA, width=1),
                fill="tonexty",
                fillcolor="rgba(0,184,148,0.15)",
                showlegend=False,
                legendgroup="proj",
                hovertemplate="P10 %{y:.2f}<extra></extra>",
            ),
            row=1,
            col=1,
        )
        fig.add_trace(
            go.Scatter(
                x=q.index,
                y=q["p50"],
                line=dict(color=AQUA, width=2),
                name=t("Projected median"),
                hovertemplate=t("Median") + " %{y:.2f}<extra></extra>",
            ),
            row=1,
            col=1,
        )

    vol_colors = [UP if c >= o else DOWN for o, c in zip(view["Open"], view["Close"], strict=True)]
    fig.add_trace(
        go.Bar(
            x=view.index,
            y=view["Volume"],
            marker_color=vol_colors,
            marker_line_width=0,
            name=t("Volume"),
            showlegend=False,
            opacity=0.6,
        ),
        row=2,
        col=1,
    )

    fig.add_trace(
        go.Scatter(x=rsi.index, y=rsi, line=dict(color=BLUE, width=2), name=tr("RSI (14)"), showlegend=False), row=3, col=1
    )
    for level in (30, 70):
        fig.add_hline(y=level, line=dict(color=AXIS, width=1), row=3, col=1)
    fig.update_yaxes(range=[0, 100], row=3, col=1)

    hist_colors = [UP if h >= 0 else DOWN for h in macd["hist"]]
    fig.add_trace(
        go.Bar(
            x=macd.index, y=macd["hist"], marker_color=hist_colors, marker_line_width=0, name=t("Histogram"), showlegend=False
        ),
        row=4,
        col=1,
    )
    fig.add_trace(
        go.Scatter(x=macd.index, y=macd["macd"], line=dict(color=BLUE, width=2), name="MACD", showlegend=False), row=4, col=1
    )
    fig.add_trace(
        go.Scatter(x=macd.index, y=macd["signal"], line=dict(color=ORANGE, width=2), name=t("Signal line"), showlegend=False),
        row=4,
        col=1,
    )

    fig.update_layout(xaxis_rangeslider_visible=False, hovermode="x unified")
    fig.update_annotations(font=dict(size=12, color=INK_2), x=0, xanchor="left")
    _layout(fig, 860)
    fig.update_layout(margin=dict(t=70), legend=dict(y=1.06))
    return fig


def dividend_history(analysis: StockAnalysis) -> go.Figure | None:
    annual = analysis.components["dividends"].details.get("annual")
    if annual is None or annual.empty:
        return None
    fig = go.Figure(
        go.Bar(
            x=[str(y) for y in annual.index],
            y=annual.values,
            marker=dict(color=BLUE, cornerradius=4),
            hovertemplate="%{x}: %{y:.3f} " + t("per share") + "<extra></extra>",
        )
    )
    fig.update_yaxes(title=t("Dividends per share ({currency})", currency=analysis.stock.profile.currency))
    return _layout(fig, 280, t("Annual dividends per share"))
