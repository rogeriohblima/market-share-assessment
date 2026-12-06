import pytest

from stockeval.analysis.base import ComponentScore, Signal, band_score, linear_score, verdict
from stockeval.analysis.scoring import PROFILES, combine
from stockeval.models import Objective


def test_linear_score_both_directions():
    assert linear_score(5, 0, 10) == 50
    assert linear_score(20, 0, 10) == 100
    assert linear_score(15, 30, 15) == 100  # lower is better
    assert linear_score(None, 0, 10) is None
    assert linear_score(float("nan"), 0, 10) is None


def test_band_score():
    assert band_score(0.4, 0.25, 0.65, 0.45) == 100
    assert band_score(0.9, 0.25, 0.65, 0.5) == pytest.approx(50)
    assert band_score(2.0, 0.25, 0.65, 0.5) == 0


def test_component_score_ignores_missing_signals():
    comp = ComponentScore(
        "x", "X", [Signal("a", "", 80, weight=1), Signal("b", "", None, weight=5), Signal("c", "", 20, weight=3)]
    )
    assert comp.score == pytest.approx((80 + 60) / 4)
    assert comp.coverage == pytest.approx(4 / 9)


def test_profiles_sum_to_100():
    for objective, weights in PROFILES.items():
        assert sum(weights.values()) == 100, objective


def test_combine_redistributes_missing_weight():
    components = {
        "technical": ComponentScore("technical", "T", [Signal("s", "", 80)]),
        "growth": ComponentScore("growth", "G", [Signal("s", "", 40)]),
        "news": ComponentScore("news", "N", [Signal("s", "", None)]),
    }
    card = combine("T", "Test", Objective.CHART, components)
    assert card.overall == pytest.approx((80 * 45 + 40 * 55) / 100)
    assert "news" not in card.effective_weights


def test_verdict_bands():
    assert verdict(None) == "Insufficient data"
    assert verdict(80) == "Strong fit"
    assert verdict(10) == "Poor fit"
