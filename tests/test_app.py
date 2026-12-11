from pathlib import Path

from streamlit.testing.v1 import AppTest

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
    monkeypatch.setattr(engine.Engine, "analyze", lambda self, tickers, settings: ([], ["AAPL: blocked"]))
    at = AppTest.from_file(APP, default_timeout=120)
    at.run()
    at.sidebar.button[0].click().run()
    assert not at.exception
    assert any("No market data could be downloaded" in e.value for e in at.error)
