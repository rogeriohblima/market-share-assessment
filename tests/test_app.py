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
