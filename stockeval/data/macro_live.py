"""Live macro-economic indicators from official, key-free public APIs.

Sources by country:
* United States — FRED (St. Louis Fed): fed funds target range, 10y Treasury, CPI.
* Brazil        — Banco Central do Brasil SGS: Selic target, IPCA 12-month.
* Germany/France — ECB Data Portal: deposit facility rate, 10y government yields.
* Canada        — Bank of Canada Valet: policy rate, 10y benchmark yield, CPI.

Every value carries its observation date. Values older than ``MAX_AGE`` are
discarded so a series that stopped updating never masquerades as current;
callers then fall back to the reference values in ``stockeval.config``.
"""

from __future__ import annotations

import csv
import io
import json
import logging
import urllib.request
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, datetime, timedelta

log = logging.getLogger(__name__)

TIMEOUT = 20  # FRED regularly takes ~10 s per series
USER_AGENT = "StockEval/0.1 (+https://github.com/rogeriohblima/market-share-assessment)"
MAX_AGE = {"daily": timedelta(days=45), "monthly": timedelta(days=150)}
FIELDS = ("policy_rate", "long_term_yield", "inflation")


@dataclass(frozen=True)
class LiveValue:
    value: float  # fraction (0.0425 == 4.25%)
    as_of: date
    source: str


Fetcher = Callable[[str], str]


def http_get(url: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept-Encoding": "identity"})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:  # noqa: S310 - fixed https URLs
        return response.read().decode("utf-8")


def _fresh(value: LiveValue | None, frequency: str, today: date) -> LiveValue | None:
    if value is None or today - value.as_of > MAX_AGE[frequency]:
        return None
    return value


# ---------------------------------------------------------------------- parsers


def parse_fred(text: str, today: date) -> list[tuple[date, float]]:
    """FRED ``fredgraph.csv``: header row, then ``YYYY-MM-DD,value`` ('.' = missing)."""
    rows = []
    for row in list(csv.reader(io.StringIO(text)))[1:]:
        if len(row) < 2 or row[1] in (".", ""):
            continue
        day = date.fromisoformat(row[0])
        if day <= today:
            rows.append((day, float(row[1])))
    return rows


def parse_bcb(text: str, today: date) -> list[tuple[date, float]]:
    """BCB SGS JSON: ``[{"data": "dd/mm/yyyy", "valor": "13.75"}]``.

    Daily series such as the Selic target are published ahead of time, so
    future-dated rows are dropped.
    """
    rows = []
    for item in json.loads(text):
        day = datetime.strptime(item["data"], "%d/%m/%Y").date()
        if day <= today:
            rows.append((day, float(item["valor"])))
    return rows


def parse_ecb(text: str, today: date) -> list[tuple[date, float]]:
    """ECB Data Portal ``format=csvdata``: TIME_PERIOD is YYYY-MM-DD or YYYY-MM."""
    rows = []
    for item in csv.DictReader(io.StringIO(text)):
        period, value = item.get("TIME_PERIOD", ""), item.get("OBS_VALUE", "")
        if not period or not value:
            continue
        day = date.fromisoformat(period if len(period) == 10 else f"{period}-01")
        if day <= today:
            rows.append((day, float(value)))
    return rows


def parse_valet(text: str, series: str, today: date) -> list[tuple[date, float]]:
    """Bank of Canada Valet JSON observations."""
    rows = []
    for obs in json.loads(text).get("observations", []):
        cell = obs.get(series)
        if cell and cell.get("v") not in (None, ""):
            day = date.fromisoformat(obs["d"])
            if day <= today:
                rows.append((day, float(cell["v"])))
    return rows


def _latest(rows: list[tuple[date, float]], source: str, scale: float = 0.01) -> LiveValue | None:
    if not rows:
        return None
    day, value = max(rows)
    return LiveValue(value * scale, day, source)


def yoy_change(rows: list[tuple[date, float]], source: str) -> LiveValue | None:
    """Year-over-year change of a monthly index level."""
    by_month = {(d.year, d.month): v for d, v in rows}
    if not rows:
        return None
    last_day, last_value = max(rows)
    previous = by_month.get((last_day.year - 1, last_day.month))
    if not previous:
        return None
    return LiveValue(last_value / previous - 1, last_day, source)


# ---------------------------------------------------------------------- countries

FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={}&cosd={}"
BCB = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{}/dados?formato=json&dataInicial={}&dataFinal={}"
ECB = "https://data-api.ecb.europa.eu/service/data/{}?lastNObservations={}&detail=dataonly&format=csvdata"
VALET = "https://www.bankofcanada.ca/valet/observations/{}/json?recent={}"


def _united_states(get: Fetcher, today: date) -> dict[str, LiveValue | None]:
    start = (today - timedelta(days=500)).isoformat()
    series = ("DFEDTARU", "DFEDTARL", "DGS10", "CPIAUCSL")
    with ThreadPoolExecutor(max_workers=len(series)) as pool:  # FRED is slow; fetch in parallel
        texts = dict(zip(series, pool.map(lambda s: get(FRED.format(s, start)), series), strict=True))
    upper = _latest(parse_fred(texts["DFEDTARU"], today), "FRED")
    lower = _latest(parse_fred(texts["DFEDTARL"], today), "FRED")
    policy = None
    if upper and lower:
        policy = LiveValue((upper.value + lower.value) / 2, min(upper.as_of, lower.as_of), "FRED (fed funds target midpoint)")
    return {
        "policy_rate": _fresh(policy, "daily", today),
        "long_term_yield": _fresh(_latest(parse_fred(texts["DGS10"], today), "FRED (10y Treasury)"), "daily", today),
        "inflation": _fresh(yoy_change(parse_fred(texts["CPIAUCSL"], today), "FRED (CPI-U YoY)"), "monthly", today),
    }


def _brazil(get: Fetcher, today: date) -> dict[str, LiveValue | None]:
    def url(series: int, days: int) -> str:
        fmt = "%d/%m/%Y"
        return BCB.format(series, (today - timedelta(days=days)).strftime(fmt), today.strftime(fmt))

    return {
        "policy_rate": _fresh(_latest(parse_bcb(get(url(432, 30)), today), "BCB (Selic target)"), "daily", today),
        "long_term_yield": None,
        "inflation": _fresh(_latest(parse_bcb(get(url(13522, 150)), today), "BCB (IPCA 12 months)"), "monthly", today),
    }


def _euro_area(country_code: str) -> Callable[[Fetcher, date], dict[str, LiveValue | None]]:
    def fetch(get: Fetcher, today: date) -> dict[str, LiveValue | None]:
        dfr = _latest(parse_ecb(get(ECB.format("FM/D.U2.EUR.4F.KR.DFR.LEV", 1)), today), "ECB (deposit facility rate)")
        ten_year = _latest(
            parse_ecb(get(ECB.format(f"IRS/M.{country_code}.L.L40.CI.0000.EUR.N.Z", 1)), today),
            "ECB (10y government bond, monthly)",
        )
        hicp = _latest(parse_ecb(get(ECB.format(f"ICP/M.{country_code}.N.000000.4.ANR", 1)), today), "ECB (HICP YoY)")
        return {
            "policy_rate": _fresh(dfr, "daily", today),
            "long_term_yield": _fresh(ten_year, "monthly", today),
            "inflation": _fresh(hicp, "monthly", today),
        }

    return fetch


def _canada(get: Fetcher, today: date) -> dict[str, LiveValue | None]:
    series = ("V39079", "BD.CDN.10YR.DQ.YLD", "STATIC_TOTALCPICHANGE")
    text = get(VALET.format(",".join(series), 5))
    return {
        "policy_rate": _fresh(_latest(parse_valet(text, series[0], today), "Bank of Canada (policy rate)"), "daily", today),
        "long_term_yield": _fresh(_latest(parse_valet(text, series[1], today), "Bank of Canada (10y benchmark)"), "daily", today),
        "inflation": _fresh(_latest(parse_valet(text, series[2], today), "Bank of Canada (CPI YoY)"), "monthly", today),
    }


COUNTRY_FETCHERS: dict[str, Callable[[Fetcher, date], dict[str, LiveValue | None]]] = {
    "United States": _united_states,
    "Brazil": _brazil,
    "Germany": _euro_area("DE"),
    "France": _euro_area("FR"),
    "Canada": _canada,
}


def fetch_country(country: str, get: Fetcher = http_get, today: date | None = None) -> dict[str, LiveValue]:
    """Return the fresh live values available for ``country`` (possibly none)."""
    fetcher = COUNTRY_FETCHERS.get(country)
    if fetcher is None:
        return {}
    today = today or date.today()

    def safe_get(url: str) -> str:
        try:
            return get(url)
        except Exception as exc:  # noqa: BLE001 - network or HTTP errors
            log.warning("Macro source unavailable (%s): %s", url, exc)
            return ""

    try:
        values = fetcher(_tolerant(safe_get), today)
    except Exception as exc:  # noqa: BLE001 - malformed payloads
        log.warning("Macro data for %s could not be parsed: %s", country, exc)
        return {}
    return {k: v for k, v in values.items() if v is not None}


def fetch_all(countries: list[str], get: Fetcher = http_get, today: date | None = None) -> dict[str, dict[str, LiveValue]]:
    with ThreadPoolExecutor(max_workers=5) as pool:
        results = pool.map(lambda c: fetch_country(c, get, today), countries)
    return dict(zip(countries, results, strict=True))


def _tolerant(get: Fetcher) -> Fetcher:
    """Turn an empty response into a payload every parser reads as 'no rows'."""

    def wrapped(url: str) -> str:
        text = get(url)
        if text:
            return text
        return "[]" if ("bcb.gov.br" in url) else ('{"observations": []}' if "bankofcanada" in url else "")

    return wrapped


# ---------------------------------------------------------------------- resolution


@dataclass
class ResolvedRates:
    """Policy rate, 10y yield and inflation with the source and date of each value."""

    values: dict[str, float]
    sources: dict[str, str]
    as_of: dict[str, date]


def reference_values(country: str) -> dict[str, LiveValue]:
    from stockeval import config

    cfg = config.COUNTRIES.get(country, config.COUNTRIES["United States"])
    label = f"Reference (reviewed {config.MACRO_REFERENCE_DATE})"
    return {
        name: LiveValue(getattr(cfg, name), date.fromisoformat(cfg.as_of.get(name, config.MACRO_REFERENCE_DATE)), label)
        for name in FIELDS
    }


def resolve(
    country: str,
    live: dict[str, LiveValue] | None = None,
    overrides: dict[str, float] | None = None,
    today: date | None = None,
) -> ResolvedRates:
    """Pick, field by field: user override > newer of (live, reference); live wins ties."""
    today = today or date.today()
    reference = reference_values(country)
    live = live or {}
    overrides = overrides or {}
    resolved = ResolvedRates({}, {}, {})
    for name in FIELDS:
        if name in overrides:
            chosen = LiveValue(overrides[name], today, "User override")
        else:
            candidates = [v for v in (live.get(name), reference[name]) if v is not None]
            chosen = max(candidates, key=lambda v: v.as_of)  # stable: live listed first wins ties
        resolved.values[name] = chosen.value
        resolved.sources[name] = chosen.source
        resolved.as_of[name] = chosen.as_of
    return resolved
