import numpy as np
import pandas as pd
import pytest

from stockeval.analysis import dividends, technical


def _yearly():
    return pd.Series([1.0, 1.1, 1.21, 1.331], index=[2021, 2022, 2023, 2024])


def test_dividend_cagr_and_streak():
    assert dividends.dividend_cagr(_yearly()) == pytest.approx(0.10)
    assert dividends.consecutive_increases(_yearly()) == 3


def test_bazin_fair_price():
    assert dividends.bazin_fair_price(pd.Series([0.6, 0.6], index=[2023, 2024]), 0.06) == pytest.approx(10)


def test_annual_dividends_drops_current_year():
    idx = pd.to_datetime(["2023-02-01", "2023-08-01", "2024-02-01"])
    out = dividends.annual_dividends(pd.Series([1, 1, 1.0], index=idx))
    assert list(out.index) == [2023]


def test_no_dividend_scores_zero(provider, macro_us):
    stock = provider.get_stock("AAPL")
    stock.metrics.dividend_yield = 0
    assert dividends.analyze(stock, macro_us).score == 0


def _series(values):
    return pd.Series(values, index=pd.bdate_range("2022-01-03", periods=len(values)))


def test_rsi_bounds():
    rng = np.random.default_rng(0)
    close = _series(100 * np.exp(np.cumsum(rng.normal(0, 0.02, 300))))
    r = technical.rsi(close).dropna()
    assert r.between(0, 100).all()
    assert technical.rsi(_series(np.linspace(10, 20, 50))).iloc[-1] == 100


def test_trend_fit_recovers_growth():
    days = 3 * 252
    close = _series(100 * np.exp(np.log(1.2) / 252 * np.arange(days)))
    fit = technical.trend_fit(close)
    assert fit.annual_growth == pytest.approx(0.2, rel=1e-6)
    assert fit.r_squared == pytest.approx(1.0)


def test_monte_carlo_deterministic_and_ordered():
    rng = np.random.default_rng(1)
    close = _series(100 * np.exp(np.cumsum(rng.normal(0.0005, 0.015, 800))))
    a, b = technical.monte_carlo(close), technical.monte_carlo(close)
    assert a.p50 == b.p50
    assert a.p10 < a.p50 < a.p90
    assert 0 <= a.prob_gain <= 1


def test_max_drawdown():
    assert technical.max_drawdown(_series([100, 120, 60, 90])) == pytest.approx(-0.5)


def test_components_handle_short_history():
    prices = pd.DataFrame({c: _series([1.0] * 10) for c in ("Open", "High", "Low", "Close", "Volume")})
    assert technical.analyze_momentum(prices).score is None
    assert technical.analyze_growth(prices).score is None
