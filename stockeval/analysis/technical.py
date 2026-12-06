"""Technical (chart) analysis.

Two components:
* ``analyze_momentum`` — trend and momentum indicators useful for short-term timing
  (moving averages, RSI, MACD, relative strength, recent returns).
* ``analyze_growth`` — the long-run growth potential implied by the price history:
  log-linear trend regression, its consistency (R²), drawdowns and a Monte Carlo
  projection of the next 12 months based on historical drift and volatility.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from stockeval.analysis.base import ComponentScore, Signal, band_score, is_number, linear_score, num, pct

TRADING_DAYS = 252


# --------------------------------------------------------------------------- indicators


def sma(close: pd.Series, window: int) -> pd.Series:
    return close.rolling(window, min_periods=window).mean()


def rsi(close: pd.Series, window: int = 14) -> pd.Series:
    """Wilder's RSI."""
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / window, adjust=False, min_periods=window).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / window, adjust=False, min_periods=window).mean()
    rs = gain / loss.replace(0, np.nan)
    out = 100 - 100 / (1 + rs)
    return out.where(loss != 0, 100.0)


def macd(close: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> pd.DataFrame:
    ema_fast = close.ewm(span=fast, adjust=False).mean()
    ema_slow = close.ewm(span=slow, adjust=False).mean()
    line = ema_fast - ema_slow
    signal_line = line.ewm(span=signal, adjust=False).mean()
    return pd.DataFrame({"macd": line, "signal": signal_line, "hist": line - signal_line})


def bollinger(close: pd.Series, window: int = 20, k: float = 2.0) -> pd.DataFrame:
    mid = sma(close, window)
    std = close.rolling(window, min_periods=window).std()
    return pd.DataFrame({"mid": mid, "upper": mid + k * std, "lower": mid - k * std})


def period_return(close: pd.Series, days: int, skip: int = 0) -> float | None:
    if len(close) <= days:
        return None
    end = close.iloc[-1 - skip]
    start = close.iloc[-1 - days]
    return float(end / start - 1) if start > 0 else None


def annualized_volatility(close: pd.Series, days: int = TRADING_DAYS) -> float | None:
    returns = np.log(close).diff().dropna().iloc[-days:]
    if len(returns) < 20:
        return None
    return float(returns.std() * np.sqrt(TRADING_DAYS))


def max_drawdown(close: pd.Series) -> float | None:
    if close.empty:
        return None
    running_max = close.cummax()
    return float((close / running_max - 1).min())


@dataclass
class TrendFit:
    annual_growth: float
    r_squared: float
    fitted: pd.Series
    slope: float
    intercept: float
    residual_std: float


def trend_fit(close: pd.Series, years: float = 3.0) -> TrendFit | None:
    """Least-squares fit of log(price) against time over the last ``years``."""
    window = close.dropna().iloc[-int(years * TRADING_DAYS) :]
    if len(window) < 60:
        return None
    t = np.arange(len(window), dtype=float)
    y = np.log(window.values.astype(float))
    slope, intercept = np.polyfit(t, y, 1)
    pred = intercept + slope * t
    ss_res = float(((y - pred) ** 2).sum())
    ss_tot = float(((y - y.mean()) ** 2).sum())
    r2 = 1 - ss_res / ss_tot if ss_tot > 0 else 0.0
    return TrendFit(
        annual_growth=float(np.exp(slope * TRADING_DAYS) - 1),
        r_squared=float(r2),
        fitted=pd.Series(np.exp(pred), index=window.index),
        slope=float(slope),
        intercept=float(intercept),
        residual_std=float(np.sqrt(ss_res / len(window))),
    )


@dataclass
class Projection:
    horizon_days: int
    last_price: float
    p10: float
    p50: float
    p90: float
    prob_gain: float
    expected_return: float
    paths_quantiles: pd.DataFrame  # columns p10, p50, p90 indexed by future business days


def monte_carlo(
    close: pd.Series,
    horizon_days: int = TRADING_DAYS,
    simulations: int = 2000,
    lookback_days: int = 3 * TRADING_DAYS,
    drift_shrink: float = 0.5,
    seed: int = 7,
) -> Projection | None:
    """Geometric Brownian motion using historical volatility.

    Historical drift is a noisy estimator of future returns, so it is shrunk
    towards zero by ``drift_shrink`` (0 = no shrink, 1 = zero drift).
    """
    returns = np.log(close).diff().dropna().iloc[-lookback_days:]
    if len(returns) < 60:
        return None
    mu = float(returns.mean()) * (1 - drift_shrink)
    sigma = float(returns.std())
    rng = np.random.default_rng(seed)
    shocks = rng.normal(mu, sigma, size=(simulations, horizon_days))
    last = float(close.iloc[-1])
    paths = last * np.exp(np.cumsum(shocks, axis=1))
    final = paths[:, -1]
    future_index = pd.bdate_range(close.index[-1] + pd.Timedelta(days=1), periods=horizon_days)
    quantiles = pd.DataFrame(
        {
            "p10": np.percentile(paths, 10, axis=0),
            "p50": np.percentile(paths, 50, axis=0),
            "p90": np.percentile(paths, 90, axis=0),
        },
        index=future_index,
    )
    return Projection(
        horizon_days=horizon_days,
        last_price=last,
        p10=float(np.percentile(final, 10)),
        p50=float(np.percentile(final, 50)),
        p90=float(np.percentile(final, 90)),
        prob_gain=float((final > last).mean()),
        expected_return=float(final.mean() / last - 1),
        paths_quantiles=quantiles,
    )


def _benchmark_relative(close: pd.Series, benchmark: pd.Series | None, days: int = 126) -> float | None:
    if benchmark is None or benchmark.empty:
        return None
    stock_ret = period_return(close, days)
    aligned = benchmark.dropna()
    bench_ret = period_return(aligned, days)
    if stock_ret is None or bench_ret is None:
        return None
    return stock_ret - bench_ret


# --------------------------------------------------------------------------- components


def analyze_momentum(prices: pd.DataFrame, benchmark: pd.Series | None = None) -> ComponentScore:
    close = prices["Close"].dropna()
    signals: list[Signal] = []
    if len(close) < 30:
        return ComponentScore(
            "technical", "Technical momentum", [Signal("Price history", f"{len(close)} days", None)], "Not enough price history."
        )

    last = float(close.iloc[-1])
    s50, s200 = sma(close, 50).iloc[-1], sma(close, 200).iloc[-1]

    above200 = last / s200 - 1 if is_number(s200) else None
    signals.append(
        Signal(
            "Price vs 200-day average",
            pct(above200),
            band_score(above200, 0.0, 0.15, 0.25),
            "Long-term uptrend if above, overextended if far above.",
            1.25,
        )
    )
    cross = s50 / s200 - 1 if is_number(s50) and is_number(s200) else None
    signals.append(
        Signal(
            "50-day vs 200-day average",
            ("Golden cross " if cross and cross > 0 else "Death cross ") + pct(cross) if cross is not None else "n/a",
            linear_score(cross, -0.08, 0.08),
        )
    )

    r = rsi(close).iloc[-1]
    rsi_score = None
    if is_number(r):
        if r > 70:
            rsi_score = linear_score(r, 85, 70) * 0.6  # overbought: risk of pullback
        elif r < 30:
            rsi_score = 55.0  # oversold: possible rebound but weak trend
        else:
            rsi_score = band_score(r, 50, 65, 25)
    state = "overbought" if is_number(r) and r > 70 else "oversold" if is_number(r) and r < 30 else "neutral"
    signals.append(
        Signal("RSI (14)", f"{r:.1f} ({state})" if is_number(r) else "n/a", rsi_score, "Above 70 overbought, below 30 oversold.")
    )

    m = macd(close)
    hist, hist_prev = m["hist"].iloc[-1], m["hist"].iloc[-5]
    macd_score = None
    if is_number(hist):
        macd_score = 70.0 if hist > 0 else 30.0
        if is_number(hist_prev):
            macd_score += 15.0 if hist > hist_prev else -15.0
    signals.append(Signal("MACD histogram", f"{hist:.3f}", macd_score, "Positive and rising signals bullish momentum."))

    r1m, r3m = period_return(close, 21), period_return(close, 63)
    r12_1 = period_return(close, TRADING_DAYS, skip=21)
    signals.append(Signal("1-month return", pct(r1m), linear_score(r1m, -0.10, 0.08), weight=0.5))
    signals.append(Signal("3-month return", pct(r3m), linear_score(r3m, -0.15, 0.15)))
    signals.append(
        Signal("12-1 month momentum", pct(r12_1), linear_score(r12_1, -0.20, 0.30), "Jegadeesh & Titman momentum factor.", 1.25)
    )

    rel = _benchmark_relative(close, benchmark)
    signals.append(Signal("6-month return vs local index", pct(rel), linear_score(rel, -0.15, 0.15), "Relative strength.", 1.25))

    vol = prices["Volume"].dropna() if "Volume" in prices else pd.Series(dtype=float)
    if len(vol) > 60 and vol.iloc[-60:].mean() > 0:
        ratio = float(vol.iloc[-10:].mean() / vol.iloc[-60:].mean())
        trend_up = (r1m or 0) > 0
        score = linear_score(ratio, 0.6, 1.6) if trend_up else linear_score(ratio, 1.6, 0.6)
        signals.append(
            Signal(
                "Volume confirmation (10d vs 60d)", f"{ratio:.2f}x", score, "Rising volume should confirm the price move.", 0.5
            )
        )

    high = float(prices["High"].iloc[-TRADING_DAYS:].max()) if "High" in prices else None
    if is_number(high) and high > 0:
        from_high = last / high - 1
        signals.append(Signal("Distance from 52-week high", pct(from_high), linear_score(from_high, -0.40, 0.0), weight=0.5))

    score = ComponentScore("technical", "Technical momentum", signals)
    trend = "uptrend" if above200 and above200 > 0 else "downtrend"
    score.summary = f"Price is in a long-term {trend}; RSI {state}; 3-month return {pct(r3m)}."
    return score


def analyze_growth(prices: pd.DataFrame, horizon_days: int = TRADING_DAYS) -> ComponentScore:
    close = prices["Close"].dropna()
    signals: list[Signal] = []
    fit = trend_fit(close)
    projection = monte_carlo(close, horizon_days=horizon_days)

    if fit is None or projection is None:
        return ComponentScore(
            "growth", "Growth potential", [Signal("Price history", f"{len(close)} days", None)], "Not enough price history."
        )

    signals.append(
        Signal(
            "Historical trend growth (3y, annualized)",
            pct(fit.annual_growth),
            linear_score(fit.annual_growth, -0.10, 0.25),
            "Slope of the log-price regression.",
            2.0,
        )
    )
    signals.append(
        Signal(
            "Trend consistency (R²)",
            f"{fit.r_squared:.2f}",
            linear_score(fit.r_squared, 0.0, 0.85) if fit.annual_growth > 0 else linear_score(fit.r_squared, 0.85, 0.0),
            "A steady trend is more likely to persist than an erratic one.",
            1.25,
        )
    )
    deviation = float(close.iloc[-1] / fit.fitted.iloc[-1] - 1)
    signals.append(
        Signal(
            "Price vs trend line",
            pct(deviation),
            band_score(deviation, -0.15, 0.05, 0.35),
            "Below trend can mean an attractive entry point if the trend holds.",
        )
    )
    long_close = close.iloc[-5 * TRADING_DAYS :]
    years = len(long_close) / TRADING_DAYS
    cagr = (long_close.iloc[-1] / long_close.iloc[0]) ** (1 / years) - 1 if years >= 1 else None
    signals.append(Signal(f"Price CAGR ({years:.0f}y)", pct(cagr), linear_score(cagr, -0.05, 0.20)))

    vol = annualized_volatility(close)
    signals.append(Signal("Annualized volatility", pct(vol), linear_score(vol, 0.60, 0.15), weight=0.75))
    mdd = max_drawdown(close.iloc[-3 * TRADING_DAYS :])
    signals.append(Signal("Max drawdown (3y)", pct(mdd), linear_score(mdd, -0.60, -0.10), weight=0.75))

    median_ret = projection.p50 / projection.last_price - 1
    signals.append(
        Signal(
            "Projected median 12-month return",
            f"{pct(median_ret)} (range {num(projection.p10)}–{num(projection.p90)})",
            linear_score(median_ret, -0.10, 0.20),
            "Monte Carlo simulation of 2,000 paths.",
            1.5,
        )
    )
    signals.append(
        Signal(
            "Probability of gain in 12 months",
            pct(projection.prob_gain, 0),
            linear_score(projection.prob_gain, 0.35, 0.75),
            weight=1.25,
        )
    )

    score = ComponentScore("growth", "Growth potential", signals)
    score.summary = (
        f"Historical trend {pct(fit.annual_growth)} a year (R² {fit.r_squared:.2f}); "
        f"simulated 12-month median {num(projection.p50)} with {pct(projection.prob_gain, 0)} chance of a gain."
    )
    score.details = {"trend": fit, "projection": projection}
    return score
