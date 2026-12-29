import pytest

from stockeval.analysis.news import phrase_adjustment, sentiment


@pytest.mark.parametrize(
    ("headline", "expected"),
    [
        ("NVIDIA Stock 12-Month Price Target Cut to $238.32, Implies 72% Upside", 1),
        ("Analysts raise price target to $300", 1),
        ("Company cuts costs, margins expand", 1),
        ("Apple shares rise after Fed rate cut", 1),
        ("Stock rallies to record high", 1),
        ("Why Nvidia Stock Just Dropped Again", -1),
        ("Why Nvidia Stock Is Down Today", -1),
        ("Company cuts full-year guidance", -1),
        ("Intel slashes dividend", -1),
        ("Tesla shares plunge after recall", -1),
    ],
)
def test_sentiment_direction(headline, expected):
    score = sentiment(headline)
    assert score * expected >= 0.25, score


def test_phrase_matches_are_removed_before_vader():
    adjustment, rest = phrase_adjustment("Company cuts full-year guidance")
    assert adjustment == pytest.approx(-0.6)
    assert "cuts" not in rest


def test_upside_scales_with_percentage_and_is_capped():
    small = sentiment("Implies 5% upside")
    large = sentiment("Implies 300% upside")
    assert 0 < small < large <= 1


def test_sentiment_is_bounded():
    text = "Stock plunges, cuts guidance, slashes dividend, layoffs, shares down 40% downside"
    assert sentiment(text) == -1.0
