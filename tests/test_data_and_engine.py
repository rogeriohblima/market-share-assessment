import pandas as pd

from stockeval import config
from stockeval.data.yahoo import _parse_yahoo_news, build_statements, dedupe
from stockeval.engine import AnalysisSettings, Engine
from stockeval.models import Objective


def test_universe_helpers():
    assert config.country_for_ticker("PETR4.SA") == "Brazil"
    assert config.country_for_ticker("XYZ.TO") == "Canada"
    assert config.country_for_ticker("ZZZZ") == "United States"
    peers = config.peers_for("ITUB4.SA", "Financial Services", "Brazil", 3)
    assert peers and all(config.lookup(p)[2] == "Brazil" for p in peers)
    assert {"PETR4.SA", "PRIO3.SA"} <= set(config.filter_universe(["Brazil"], ["Energy"]))
    assert all(config.lookup(t)[1] == "Energy" for t in config.filter_universe(["Brazil"], ["Energy"]))
    for country in config.UNIVERSE:
        assert country in config.COUNTRIES
    for _t, _n, sector, _c in config.all_universe_entries():
        assert sector in config.SECTOR_TRAITS


def test_parse_yahoo_news_formats():
    new = {
        "content": {
            "title": "A",
            "pubDate": "2026-01-02T10:00:00Z",
            "provider": {"displayName": "Reuters"},
            "canonicalUrl": {"url": "http://a"},
        }
    }
    old = {"title": "B", "publisher": "AP", "link": "http://b", "providerPublishTime": 1767348000}
    a, b = _parse_yahoo_news(new), _parse_yahoo_news(old)
    assert (a.title, a.publisher, a.url) == ("A", "Reuters", "http://a")
    assert (b.title, b.publisher, b.url) == ("B", "AP", "http://b")
    assert len(dedupe([a, a, b])) == 2


def test_build_statements_aligns_by_year():
    d1, d0 = pd.Timestamp("2025-12-31"), pd.Timestamp("2024-12-31")
    income = pd.DataFrame({d1: {"Net Income": 10.0, "Total Revenue": 100.0}, d0: {"Net Income": 8.0, "Total Revenue": 90.0}})
    balance = pd.DataFrame(
        {pd.Timestamp("2025-12-28"): {"Total Assets": 500.0}, pd.Timestamp("2024-12-29"): {"Total Assets": 450.0}}
    )
    s = build_statements(income, balance, pd.DataFrame())
    assert s.years == [2025, 2024]
    assert s.series("net_income") == [10.0, 8.0]
    assert s.series("total_assets") == [500.0, 450.0]
    assert s.series("free_cash_flow") == [None, None]


def test_engine_end_to_end(provider):
    engine = Engine(provider)
    for objective in Objective:
        results, errors = engine.analyze(["AAPL", "PETR4.SA", "HSBA.L"], AnalysisSettings(objective=objective))
        assert not errors
        scores = [r.card.overall for r in results]
        assert scores == sorted(scores, reverse=True)
        assert all(0 <= s <= 100 for s in scores)


def test_engine_reports_bad_ticker():
    class Broken:
        name = "broken"

        def get_stock(self, ticker):
            raise RuntimeError("boom")

    results, errors = Engine(Broken()).analyze(["NOPE"], AnalysisSettings())
    assert results == [] and "boom" in errors[0]
