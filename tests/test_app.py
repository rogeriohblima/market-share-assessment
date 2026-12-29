from pathlib import Path

from streamlit.testing.v1 import AppTest

from stockeval import config
from stockeval.data import macro_live

APP = str(Path(__file__).resolve().parents[1] / "app.py")


def test_app_runs_in_demo_mode(monkeypatch):
    monkeypatch.setattr(macro_live, "fetch_country", lambda *a, **k: {})  # no network in tests
    at = AppTest.from_file(APP, default_timeout=120)
    at.run()
    assert not at.exception
    at.sidebar.radio[0].set_value("demo").run()
    at.sidebar.button[0].click().run()
    assert not at.exception
    assert len(at.tabs) == 5
    assert len(at.dataframe) > 0


def test_app_explains_when_live_data_is_unavailable(monkeypatch):
    from stockeval import engine

    monkeypatch.setattr(macro_live, "fetch_country", lambda *a, **k: {})
    from stockeval.data.yahoo import YahooProvider

    monkeypatch.setattr(YahooProvider, "get_market_caps", lambda self, tickers: {})
    monkeypatch.setattr(engine.Engine, "analyze", lambda self, tickers, settings: ([], ["AAPL: blocked"]))
    at = AppTest.from_file(APP, default_timeout=120)
    at.run()
    at.sidebar.button[0].click().run()
    assert not at.exception
    assert any("No market data could be downloaded" in e.value for e in at.error)


def test_app_selects_brazilian_sector_leaders(monkeypatch):
    monkeypatch.setattr(macro_live, "fetch_country", lambda *a, **k: {})
    at = AppTest.from_file(APP, default_timeout=120)
    at.run()
    at.sidebar.radio[0].set_value("demo").run()
    at.sidebar.multiselect[0].set_value(["Brazil"]).run()
    at.sidebar.radio[1].set_value("sector_leaders").run()
    stocks = next(m for m in at.sidebar.multiselect if m.label == "Stocks").value
    assert "PETR4.SA" in stocks and "ITUB4.SA" in stocks
    assert len(stocks) == len({config.lookup(t)[1] for t in config.filter_universe(["Brazil"], None)})
    at.sidebar.button[0].click().run()
    assert not at.exception
    assert len(at.dataframe) > 0
