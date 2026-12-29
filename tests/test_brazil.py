import pytest

from stockeval import config
from stockeval.analysis.news import classify, sentiment
from stockeval.data.yahoo import short_company_name


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("petr4", "PETR4.SA"),
        ("TAEE11", "TAEE11.SA"),
        ("ROXO34", "ROXO34.SA"),
        ("PETR4.SA", "PETR4.SA"),
        ("AAPL", "AAPL"),
        ("GOOGL", "GOOGL"),
        ("BT-A.L", "BT-A.L"),
    ],
)
def test_normalize_ticker(raw, expected):
    assert config.normalize_ticker(raw) == expected


def test_brazil_universe_has_every_sector_and_reference_caps():
    entries = [(t, s) for t, _n, s, c in config.all_universe_entries() if c == "Brazil"]
    assert len(entries) >= 80
    assert {s for _t, s in entries} == set(config.SECTORS)
    assert all(config.MARKET_CAP_REFERENCE.get(t, 0) > 0 for t, _s in entries)


def test_largest_companies_are_ranked_by_market_cap():
    top = config.select_stocks("largest", ["Brazil"], top_n=5)
    assert len(top) == 5
    caps = [config.market_cap(t) for t in top]
    assert caps == sorted(caps, reverse=True)
    rest = config.filter_universe(["Brazil"], None)
    assert caps[-1] >= max(config.market_cap(t) for t in rest if t not in top)


def test_sector_selection_and_sector_leaders():
    utilities = config.select_stocks("sector", ["Brazil"], ["Utilities"])
    assert utilities and all(config.lookup(t)[1] == "Utilities" for t in utilities)
    leaders = config.select_stocks("sector_leaders", ["Brazil"], per_sector=2)
    by_sector: dict[str, list[str]] = {}
    for t in leaders:
        by_sector.setdefault(config.lookup(t)[1], []).append(t)
    assert set(by_sector) == set(config.SECTORS)
    assert all(len(v) <= 2 for v in by_sector.values())
    assert by_sector["Utilities"] == utilities[:2]


def test_live_market_caps_reorder_but_implausible_values_are_ignored():
    live = {"TOTS3.SA": 900.0, "ITUB4.SA": 1.0}  # 900 is >4x the reference: rejected
    assert config.market_cap("TOTS3.SA", live) == config.MARKET_CAP_REFERENCE["TOTS3.SA"]
    assert config.market_cap("ITUB4.SA", {"ITUB4.SA": 40.0}) == 40.0
    assert config.rank_by_size(["ITUB4.SA", "VALE3.SA"], {"ITUB4.SA": 30.0})[0] == "VALE3.SA"


def test_short_company_name():
    assert short_company_name("Petróleo Brasileiro S.A. - Petrobras") == "Petrobras"
    assert short_company_name("Itaú Unibanco Holding S.A.") == "Itaú Unibanco"


@pytest.mark.parametrize(
    ("headline", "expected"),
    [
        ("Petrobras dispara após lucro recorde no 3T", 1),
        ("BTG eleva preço-alvo de WEG; potencial de valorização de 25%", 1),
        ("Taesa anuncia dividendos", 1),
        ("Ações da Vale despencam com queda do minério", -1),
        ("Magazine Luiza tem prejuízo e ações recuam", -1),
        ("Bradesco corta projeção de lucro", -1),
    ],
)
def test_portuguese_headlines(headline, expected):
    assert sentiment(headline) * expected >= 0.25


def test_portuguese_categories():
    assert classify("Itaú aprova pagamento de JCP") == "Capital return"
    assert classify("Copom mantém a Selic") == "Macro & market"
    assert classify("Santander Brasil tem lucro acima do esperado no trimestre") == "Earnings"
