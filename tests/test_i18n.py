import ast
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from stockeval import config, i18n
from stockeval.analysis.news import score_items
from stockeval.data import macro_live
from stockeval.data.demo import DemoProvider
from stockeval.engine import AnalysisSettings, Engine
from stockeval.models import Objective

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def portuguese():
    i18n.set_language("pt")
    yield
    i18n.set_language("en")


def _analysis_texts():
    engine = Engine(DemoProvider())
    tickers = [t for t, _n, _s, _c in config.all_universe_entries()]
    for objective in (Objective.LONG_TERM, Objective.DIVIDENDS):
        results, _errors = engine.analyze(tickers, AnalysisSettings(objective=objective, peer_count=3))
        yield objective.label
        for a in results:
            yield a.card.verdict
            for comp in a.components.values():
                yield comp.name
                yield comp.summary
                for s in comp.signals:
                    yield from (s.name, s.value, s.comment)
            yield from a.components["graham"].details["criteria"]
            piotroski = a.components["fundamentals"].details.get("piotroski")
            if piotroski:
                yield from piotroski.tests
            for n in score_items(a.news):
                yield from (n.category, n.label, n.impact_level)


def test_every_analysis_text_has_a_portuguese_translation():
    missing = sorted({text for text in _analysis_texts() if text and i18n.untranslated(text)})
    assert missing == []


@pytest.mark.parametrize(
    "text",
    [
        "Not enough price history.",
        "No recent news found.",
        "No competitors available for comparison.",
        "No dividend income: unsuitable for an income objective.",
        "Fundamentals are broadly average.",
        "n/a for financials",
        "Graham Number n/a vs price 12.5.",
        "Brazil: policy rate 13.75%, 10y 15.3%, inflation 4.6% (live + reference data).",
        "Reference (reviewed 2026-12-10)",
        "User override",
        "No price history for XYZ. Check the symbol.",
        "Could not download data for XYZ: timeout. Retry later.",
        "XYZ: No price history for XYZ. Check the symbol.",
        "1200 days",
        "USD strengthened 2.1%",
        "1.25 (grey zone)",
        "Golden cross 3.4%",
        "Compared with AAPL, MSFT. Leads on ROE, Net margin. Lags on P/E.",
        "Strengths: Return on equity, Current ratio. Weaknesses: Revenue growth (YoY).",
    ],
)
def test_rare_branches_are_translated(text):
    assert not i18n.untranslated(text)


def test_translations(portuguese):
    assert i18n.tr("Compared with AAPL, MSFT. Lags on P/E.") == "Comparada com AAPL, MSFT. Fica atrás em P/L."
    assert i18n.tr("Brazil: policy rate 13.75%, 10y 15.3%, inflation 4.6% (live + reference data).") == (
        "Brasil: taxa básica 13,75%, 10 anos 15,3%, inflação 4,6% (dados: ao vivo + referência)."
    )
    assert i18n.tr("Technology rate sensitivity -0.6; restrictive real rates (1.2% vs neutral).") == (
        "Sensibilidade de Tecnologia a juros -0,6; juros reais restritivos (1,2% vs neutro)."
    )
    assert i18n.t("Ranking for {objective}", objective="x") == "Ranking para x"


def test_english_is_unchanged():
    text = "Compared with AAPL, MSFT. Lags on P/E."
    assert i18n.tr(text) == text
    assert i18n.t("Run analysis") == "Run analysis"


def test_brazilian_number_format(portuguese):
    assert i18n.localize_numbers("1,234.56 and 12.3% and 4.5B, PETR4.SA, 7203.T, BT-A.L") == (
        "1.234,56 and 12,3% and 4,5 bi, PETR4.SA, 7203.T, BT-A.L"
    )


def _t_literals(path: Path) -> set[str]:
    found = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "t" and node.args:
            arg = node.args[0]
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                found.add(arg.value)
    return found


def test_every_interface_string_has_a_portuguese_translation():
    tree = ast.parse((ROOT / "app.py").read_text(encoding="utf-8"))
    disclaimer = next(
        ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign) and n.targets[0].id == "DISCLAIMER"
    )
    literals = _t_literals(ROOT / "app.py") | _t_literals(ROOT / "stockeval" / "ui" / "charts.py")
    literals |= {"Pessimistic (P10)", "Median (P50)", "Optimistic (P90)", "policy rate", "long term yield", "inflation"}
    literals.add(disclaimer)
    assert sorted(s for s in literals if s not in i18n.UI) == []


def test_methodology_has_both_languages():
    assert set(i18n.METHODOLOGY) == set(i18n.LANGUAGES) == set(i18n.TABLE_HEADER)


def test_switching_language_keeps_selections(monkeypatch):
    monkeypatch.setattr(macro_live, "fetch_country", lambda *a, **k: {})
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=120)
    at.run()
    at.sidebar.radio[0].set_value("demo").run()
    at.sidebar.selectbox[1].set_value(Objective.DIVIDENDS).run()
    at.sidebar.multiselect[0].set_value(["Brazil"]).run()
    at.sidebar.selectbox[0].set_value("pt").run()
    assert not at.exception
    assert at.sidebar.radio[0].value == "demo"
    assert at.sidebar.selectbox[1].value == Objective.DIVIDENDS
    assert at.sidebar.multiselect[0].value == ["Brazil"]
    assert at.sidebar.button[0].label == "Analisar"


def test_app_runs_in_portuguese(monkeypatch):
    monkeypatch.setattr(macro_live, "fetch_country", lambda *a, **k: {})
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=120)
    at.run()
    at.sidebar.selectbox[0].set_value("pt").run()
    at.sidebar.radio[0].set_value("demo").run()
    at.sidebar.button[0].click().run()
    assert not at.exception
    assert [tab.label for tab in at.tabs][1] == "🔍 Detalhes da ação"
    assert any("Ranking para" in m.value for m in at.subheader)
