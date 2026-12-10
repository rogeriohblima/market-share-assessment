from datetime import date

import pytest

from stockeval.data import macro_live as ml

TODAY = date(2026, 12, 10)


def test_parsers():
    fred = "observation_date,DGS10\n2026-12-08,5.01\n2026-12-09,.\n2026-12-11,9.99\n"
    assert ml.parse_fred(fred, TODAY) == [(date(2026, 12, 8), 5.01)]
    bcb = '[{"data":"09/12/2026","valor":"13.75"},{"data":"27/01/2027","valor":"13.75"}]'
    assert ml.parse_bcb(bcb, TODAY) == [(date(2026, 12, 9), 13.75)]
    ecb = "KEY,TIME_PERIOD,OBS_VALUE\nX,2026-11,3.29\nY,2026-12-10,2.5\n"
    assert ml.parse_ecb(ecb, TODAY) == [(date(2026, 11, 1), 3.29), (date(2026, 12, 10), 2.5)]
    valet = '{"observations":[{"d":"2026-12-09","V39079":{"v":"2.50"}},{"d":"2026-10-01","X":{"v":"3.1"}}]}'
    assert ml.parse_valet(valet, "V39079", TODAY) == [(date(2026, 12, 9), 2.5)]


def test_yoy_change():
    rows = [(date(2025, 11, 1), 100.0), (date(2026, 10, 1), 103.0), (date(2026, 11, 1), 103.7)]
    value = ml.yoy_change(rows, "x")
    assert value.value == pytest.approx(0.037)
    assert value.as_of == date(2026, 11, 1)


def test_stale_series_is_discarded():
    old = ml.LiveValue(0.019, date(2025, 12, 1), "ECB")
    assert ml._fresh(old, "monthly", TODAY) is None
    assert ml._fresh(ml.LiveValue(0.03, date(2026, 11, 1), "ECB"), "monthly", TODAY) is not None


def _fake_get(responses):
    def get(url):
        for key, text in responses.items():
            if key in url:
                return text
        raise OSError("offline")

    return get


def test_fetch_brazil_with_fake_http():
    get = _fake_get(
        {
            "sgs.432": '[{"data":"09/12/2026","valor":"13.75"}]',
            "sgs.13522": '[{"data":"01/10/2026","valor":"4.63"}]',
        }
    )
    out = ml.fetch_country("Brazil", get, TODAY)
    assert out["policy_rate"].value == pytest.approx(0.1375)
    assert out["inflation"].value == pytest.approx(0.0463)
    assert "long_term_yield" not in out


def test_fetch_survives_network_failure():
    assert ml.fetch_country("Canada", _fake_get({}), TODAY) == {}
    assert ml.fetch_country("Japan", _fake_get({}), TODAY) == {}


def test_resolve_prefers_newer_and_overrides():
    live = {
        "policy_rate": ml.LiveValue(0.03875, date(2026, 12, 9), "FRED"),  # older than reference
        "inflation": ml.LiveValue(0.040, date(2026, 12, 1), "FRED"),  # newer than reference
    }
    r = ml.resolve("United States", live, {"long_term_yield": 0.05}, TODAY)
    assert r.sources["policy_rate"].startswith("Reference")
    assert r.values["inflation"] == 0.040 and r.sources["inflation"] == "FRED"
    assert r.values["long_term_yield"] == 0.05 and r.sources["long_term_yield"] == "User override"
