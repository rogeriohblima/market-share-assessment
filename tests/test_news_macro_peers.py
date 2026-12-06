import dataclasses
from datetime import datetime, timedelta, timezone

from stockeval.analysis import macro, news, peers
from stockeval.models import NewsItem

NOW = datetime(2026, 6, 30, tzinfo=timezone.utc)


def _item(title, days=1):
    return NewsItem(title=title, publisher="X", url="", published=NOW - timedelta(days=days))


def test_sentiment_direction():
    assert news.sentiment("Company beats estimates and raises guidance") > 0.3
    assert news.sentiment("Company faces fraud investigation, shares plunge") < -0.3


def test_classify():
    assert news.classify("Shares fall after analysts downgraded the stock") == "Analyst rating"
    assert news.classify("Firm agrees to acquisition by rival in $5B deal") == "M&A"


def test_news_score_direction():
    good = news.analyze([_item("Company beats earnings, raises outlook, record profit")] * 8, NOW)
    bad = news.analyze([_item("Company misses earnings, cuts outlook amid lawsuit")] * 8, NOW)
    assert good.score > 60 > 40 > bad.score


def test_recency_weighting():
    scored = news.score_items([_item("Record profit", 0), _item("Record profit", 30)], NOW)
    assert scored[0].weight > scored[1].weight * 10


def test_empty_news():
    assert news.analyze([], NOW).score is None


def test_macro_rates_hurt_real_estate_more_than_banks(provider, macro_us):
    tight = dataclasses.replace(macro_us, policy_rate=0.08, inflation=0.02)  # very restrictive
    reit = provider.get_stock("O")
    bank = provider.get_stock("JPM")
    rate = lambda s: macro.analyze(s, tight).signals[0].score  # noqa: E731
    assert rate(bank) > 50 > rate(reit)


def test_peers_percentiles(provider):
    stock = provider.get_stock("JPM")
    group = [provider.get_stock(t) for t in ("BAC", "WFC", "GS")]
    comp = peers.analyze(stock, group)
    assert comp.score is not None
    assert len(comp.details["table"]) == 4
    assert peers.analyze(stock, []).score is None
