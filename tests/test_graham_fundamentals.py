import math

import pandas as pd
import pytest

from stockeval.analysis import fundamentals, graham
from stockeval.models import Statements


def test_graham_number():
    assert graham.graham_number(2.0, 20.0) == pytest.approx(math.sqrt(22.5 * 40))
    assert graham.graham_number(-1, 10) is None


def test_graham_formula_rebases_to_bond_yield():
    # With Y = 4.4% the formula reduces to EPS * (8.5 + 2g).
    assert graham.graham_formula_value(2.0, 0.05, 0.044) == pytest.approx(2.0 * (8.5 + 10))
    # Growth is capped at 15%.
    assert graham.graham_formula_value(1.0, 0.50, 0.044) == pytest.approx(8.5 + 30)


def test_dividend_years_counts_consecutive_run():
    idx = pd.to_datetime(["2015-03-01", "2020-03-01", "2021-03-01", "2022-03-01"])
    assert graham._dividend_years(pd.Series([1, 1, 1, 1], index=idx)) == 3


def test_graham_analysis_runs(provider, macro_us):
    stock = provider.get_stock("KO")
    comp = graham.analyze(stock, macro_us)
    assert 0 <= comp.score <= 100
    assert set(comp.details["criteria"]) >= {"Moderate P/E", "Dividend record"}


def test_piotroski_perfect_score():
    s = Statements(
        years=[2025, 2024],
        items={
            "net_income": [120, 100],
            "total_assets": [1000, 1000],
            "operating_cash_flow": [150, 110],
            "long_term_debt": [100, 200],
            "current_assets": [400, 300],
            "current_liabilities": [200, 200],
            "shares": [100, 100],
            "gross_profit": [450, 400],
            "revenue": [1000, 950],
        },
    )
    result = fundamentals.piotroski(s)
    assert result.score == 9
    assert result.evaluated == 9


def test_altman_z_none_for_financials(provider):
    assert fundamentals.altman_z(provider.get_stock("JPM")) is None
    assert fundamentals.altman_z(provider.get_stock("CAT")) is not None
