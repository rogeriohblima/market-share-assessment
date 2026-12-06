"""YahooProvider with a fake yfinance module (no network)."""

import numpy as np
import pandas as pd
import pytest

from stockeval.data import yahoo


class FakeTicker:
    def __init__(self, symbol):
        self.symbol = symbol
        idx = pd.bdate_range("2023-01-02", periods=400)
        close = np.linspace(400, 500, len(idx))  # pence
        self._prices = pd.DataFrame(
            {"Open": close, "High": close * 1.01, "Low": close * 0.99, "Close": close, "Volume": 1e6}, index=idx
        )
        self.dividends = pd.Series([10.0, 10.0], index=pd.to_datetime(["2024-03-01", "2024-09-01"]))
        self.info = {
            "currency": "GBp",
            "financialCurrency": "USD",
            "longName": "Fake plc",
            "sector": "Energy",
            "trailingEps": 0.5,  # USD
            "bookValue": 4.0,  # USD
            "trailingPE": 8.0,
            "debtToEquity": 50.0,
            "marketCap": 1e10,
            "fiftyTwoWeekHigh": 510.0,
        }
        self.news = []
        self.income_stmt = pd.DataFrame()
        self.balance_sheet = pd.DataFrame()
        self.cashflow = pd.DataFrame()

    def history(self, period="5y", auto_adjust=True):
        if self.symbol == "GBP=X":  # GBP per USD
            return pd.DataFrame({"Close": [0.8]}, index=pd.bdate_range("2024-10-01", periods=1))
        return self._prices


class FakeYF:
    Ticker = FakeTicker


@pytest.fixture
def provider(monkeypatch):
    p = yahoo.YahooProvider.__new__(yahoo.YahooProvider)
    p._yf, p.history_period, p._fx_cache = FakeYF(), "5y", {}
    monkeypatch.setattr(yahoo, "google_news", lambda *a, **k: [])
    return p


def test_pence_and_currency_normalization(provider):
    stock = provider.get_stock("FAKE.L")
    assert stock.profile.currency == "GBP"
    assert stock.metrics.price == pytest.approx(5.0)  # 500p -> £5
    assert stock.metrics.high_52w == pytest.approx(5.10)
    assert stock.metrics.eps_ttm == pytest.approx(0.4)  # USD 0.5 * 0.8
    assert stock.metrics.book_value_per_share == pytest.approx(3.2)
    assert stock.metrics.debt_to_equity == pytest.approx(0.5)
    assert stock.metrics.dividend_yield == pytest.approx(0.1 / 5.0)  # only the dividend inside the trailing year
    assert stock.profile.country == "United Kingdom"
