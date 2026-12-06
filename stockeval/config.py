"""Static configuration: stock universe, country macro references and sector traits.

Macro reference values are *defaults* used when live data is not available.
They drift over time; every one of them can be overridden from the app sidebar.
"""

from __future__ import annotations

from dataclasses import dataclass

MACRO_REFERENCE_DATE = "2025-12"

SECTORS = (
    "Basic Materials",
    "Communication Services",
    "Consumer Cyclical",
    "Consumer Defensive",
    "Energy",
    "Financial Services",
    "Healthcare",
    "Industrials",
    "Real Estate",
    "Technology",
    "Utilities",
)


@dataclass(frozen=True)
class CountryConfig:
    name: str
    currency: str
    benchmark: str  # Yahoo Finance index ticker
    policy_rate: float  # reference central-bank rate (fraction)
    long_term_yield: float  # reference 10y government yield (fraction)
    inflation: float  # reference CPI YoY (fraction)
    yield_ticker: str | None = None  # live 10y yield ticker, quoted in percent
    emerging: bool = False


COUNTRIES: dict[str, CountryConfig] = {
    "United States": CountryConfig("United States", "USD", "^GSPC", 0.0375, 0.0415, 0.028, yield_ticker="^TNX"),
    "Brazil": CountryConfig("Brazil", "BRL", "^BVSP", 0.15, 0.137, 0.046, emerging=True),
    "United Kingdom": CountryConfig("United Kingdom", "GBP", "^FTSE", 0.04, 0.045, 0.036),
    "Germany": CountryConfig("Germany", "EUR", "^GDAXI", 0.02, 0.027, 0.022),
    "France": CountryConfig("France", "EUR", "^FCHI", 0.02, 0.035, 0.010),
    "Japan": CountryConfig("Japan", "JPY", "^N225", 0.0075, 0.019, 0.029),
    "Canada": CountryConfig("Canada", "CAD", "^GSPTSE", 0.0225, 0.032, 0.022),
}

# ticker -> (company name, sector), grouped by country.
UNIVERSE: dict[str, dict[str, tuple[str, str]]] = {
    "United States": {
        "AAPL": ("Apple", "Technology"),
        "MSFT": ("Microsoft", "Technology"),
        "NVDA": ("NVIDIA", "Technology"),
        "ORCL": ("Oracle", "Technology"),
        "ADBE": ("Adobe", "Technology"),
        "INTC": ("Intel", "Technology"),
        "JPM": ("JPMorgan Chase", "Financial Services"),
        "BAC": ("Bank of America", "Financial Services"),
        "WFC": ("Wells Fargo", "Financial Services"),
        "GS": ("Goldman Sachs", "Financial Services"),
        "JNJ": ("Johnson & Johnson", "Healthcare"),
        "PFE": ("Pfizer", "Healthcare"),
        "MRK": ("Merck & Co.", "Healthcare"),
        "ABBV": ("AbbVie", "Healthcare"),
        "UNH": ("UnitedHealth Group", "Healthcare"),
        "KO": ("Coca-Cola", "Consumer Defensive"),
        "PEP": ("PepsiCo", "Consumer Defensive"),
        "PG": ("Procter & Gamble", "Consumer Defensive"),
        "WMT": ("Walmart", "Consumer Defensive"),
        "COST": ("Costco", "Consumer Defensive"),
        "XOM": ("Exxon Mobil", "Energy"),
        "CVX": ("Chevron", "Energy"),
        "COP": ("ConocoPhillips", "Energy"),
        "NEE": ("NextEra Energy", "Utilities"),
        "DUK": ("Duke Energy", "Utilities"),
        "SO": ("Southern Company", "Utilities"),
        "CAT": ("Caterpillar", "Industrials"),
        "HON": ("Honeywell", "Industrials"),
        "UPS": ("United Parcel Service", "Industrials"),
        "GOOGL": ("Alphabet", "Communication Services"),
        "META": ("Meta Platforms", "Communication Services"),
        "VZ": ("Verizon", "Communication Services"),
        "T": ("AT&T", "Communication Services"),
        "AMZN": ("Amazon", "Consumer Cyclical"),
        "TSLA": ("Tesla", "Consumer Cyclical"),
        "HD": ("Home Depot", "Consumer Cyclical"),
        "MCD": ("McDonald's", "Consumer Cyclical"),
        "O": ("Realty Income", "Real Estate"),
        "PLD": ("Prologis", "Real Estate"),
        "SPG": ("Simon Property Group", "Real Estate"),
        "LIN": ("Linde", "Basic Materials"),
        "NEM": ("Newmont", "Basic Materials"),
        "FCX": ("Freeport-McMoRan", "Basic Materials"),
    },
    "Brazil": {
        "ITUB4.SA": ("Itaú Unibanco", "Financial Services"),
        "BBDC4.SA": ("Bradesco", "Financial Services"),
        "BBAS3.SA": ("Banco do Brasil", "Financial Services"),
        "SANB11.SA": ("Santander Brasil", "Financial Services"),
        "BBSE3.SA": ("BB Seguridade", "Financial Services"),
        "PETR4.SA": ("Petrobras", "Energy"),
        "PRIO3.SA": ("PRIO", "Energy"),
        "VALE3.SA": ("Vale", "Basic Materials"),
        "GGBR4.SA": ("Gerdau", "Basic Materials"),
        "SUZB3.SA": ("Suzano", "Basic Materials"),
        "TAEE11.SA": ("Taesa", "Utilities"),
        "EGIE3.SA": ("Engie Brasil", "Utilities"),
        "SBSP3.SA": ("Sabesp", "Utilities"),
        "CPLE6.SA": ("Copel", "Utilities"),
        "ABEV3.SA": ("Ambev", "Consumer Defensive"),
        "LREN3.SA": ("Lojas Renner", "Consumer Cyclical"),
        "MGLU3.SA": ("Magazine Luiza", "Consumer Cyclical"),
        "WEGE3.SA": ("WEG", "Industrials"),
        "RDOR3.SA": ("Rede D'Or", "Healthcare"),
        "VIVT3.SA": ("Telefônica Brasil", "Communication Services"),
        "TIMS3.SA": ("TIM Brasil", "Communication Services"),
        "TOTS3.SA": ("TOTVS", "Technology"),
    },
    "United Kingdom": {
        "HSBA.L": ("HSBC", "Financial Services"),
        "BARC.L": ("Barclays", "Financial Services"),
        "LLOY.L": ("Lloyds Banking Group", "Financial Services"),
        "SHEL.L": ("Shell", "Energy"),
        "BP.L": ("BP", "Energy"),
        "AZN.L": ("AstraZeneca", "Healthcare"),
        "GSK.L": ("GSK", "Healthcare"),
        "ULVR.L": ("Unilever", "Consumer Defensive"),
        "DGE.L": ("Diageo", "Consumer Defensive"),
        "BATS.L": ("British American Tobacco", "Consumer Defensive"),
        "RIO.L": ("Rio Tinto", "Basic Materials"),
        "GLEN.L": ("Glencore", "Basic Materials"),
        "NG.L": ("National Grid", "Utilities"),
        "SSE.L": ("SSE", "Utilities"),
        "VOD.L": ("Vodafone", "Communication Services"),
        "BT-A.L": ("BT Group", "Communication Services"),
    },
    "Germany": {
        "SAP.DE": ("SAP", "Technology"),
        "IFX.DE": ("Infineon", "Technology"),
        "ALV.DE": ("Allianz", "Financial Services"),
        "DBK.DE": ("Deutsche Bank", "Financial Services"),
        "MUV2.DE": ("Munich Re", "Financial Services"),
        "SIE.DE": ("Siemens", "Industrials"),
        "BAS.DE": ("BASF", "Basic Materials"),
        "MBG.DE": ("Mercedes-Benz Group", "Consumer Cyclical"),
        "BMW.DE": ("BMW", "Consumer Cyclical"),
        "VOW3.DE": ("Volkswagen", "Consumer Cyclical"),
        "DTE.DE": ("Deutsche Telekom", "Communication Services"),
        "EOAN.DE": ("E.ON", "Utilities"),
        "RWE.DE": ("RWE", "Utilities"),
        "BAYN.DE": ("Bayer", "Healthcare"),
    },
    "France": {
        "MC.PA": ("LVMH", "Consumer Cyclical"),
        "OR.PA": ("L'Oréal", "Consumer Defensive"),
        "TTE.PA": ("TotalEnergies", "Energy"),
        "SAN.PA": ("Sanofi", "Healthcare"),
        "BNP.PA": ("BNP Paribas", "Financial Services"),
        "AIR.PA": ("Airbus", "Industrials"),
        "ENGI.PA": ("Engie", "Utilities"),
        "CAP.PA": ("Capgemini", "Technology"),
    },
    "Japan": {
        "7203.T": ("Toyota Motor", "Consumer Cyclical"),
        "6758.T": ("Sony Group", "Technology"),
        "8035.T": ("Tokyo Electron", "Technology"),
        "6861.T": ("Keyence", "Technology"),
        "8306.T": ("Mitsubishi UFJ Financial", "Financial Services"),
        "8316.T": ("Sumitomo Mitsui Financial", "Financial Services"),
        "9432.T": ("NTT", "Communication Services"),
        "9984.T": ("SoftBank Group", "Communication Services"),
        "4502.T": ("Takeda Pharmaceutical", "Healthcare"),
        "8058.T": ("Mitsubishi Corp.", "Industrials"),
    },
    "Canada": {
        "RY.TO": ("Royal Bank of Canada", "Financial Services"),
        "TD.TO": ("Toronto-Dominion Bank", "Financial Services"),
        "BNS.TO": ("Bank of Nova Scotia", "Financial Services"),
        "ENB.TO": ("Enbridge", "Energy"),
        "CNQ.TO": ("Canadian Natural Resources", "Energy"),
        "SHOP.TO": ("Shopify", "Technology"),
        "CNR.TO": ("Canadian National Railway", "Industrials"),
        "FTS.TO": ("Fortis", "Utilities"),
        "BCE.TO": ("BCE", "Communication Services"),
        "NTR.TO": ("Nutrien", "Basic Materials"),
    },
}


@dataclass(frozen=True)
class SectorTraits:
    """Heuristic macro sensitivities, each in [-1, 1].

    rate: > 0 benefits from higher real interest rates (e.g. banks' net interest margin),
          < 0 is hurt by them (long-duration cash flows, leveraged, bond proxies).
    fx:   > 0 benefits when the local currency weakens (exporters, USD-priced commodities),
          < 0 is hurt (importers, foreign-currency debt).
    cyclical: sensitivity to the economic cycle / broad market trend.
    """

    rate: float
    fx: float
    cyclical: float


SECTOR_TRAITS: dict[str, SectorTraits] = {
    "Basic Materials": SectorTraits(rate=-0.2, fx=0.8, cyclical=0.8),
    "Communication Services": SectorTraits(rate=-0.4, fx=-0.2, cyclical=0.4),
    "Consumer Cyclical": SectorTraits(rate=-0.6, fx=-0.5, cyclical=0.9),
    "Consumer Defensive": SectorTraits(rate=-0.3, fx=-0.2, cyclical=0.2),
    "Energy": SectorTraits(rate=0.0, fx=0.7, cyclical=0.7),
    "Financial Services": SectorTraits(rate=0.5, fx=0.0, cyclical=0.7),
    "Healthcare": SectorTraits(rate=-0.2, fx=0.1, cyclical=0.2),
    "Industrials": SectorTraits(rate=-0.3, fx=0.3, cyclical=0.8),
    "Real Estate": SectorTraits(rate=-1.0, fx=-0.2, cyclical=0.6),
    "Technology": SectorTraits(rate=-0.6, fx=0.2, cyclical=0.7),
    "Utilities": SectorTraits(rate=-0.8, fx=-0.3, cyclical=0.1),
}
DEFAULT_TRAITS = SectorTraits(rate=-0.3, fx=0.0, cyclical=0.5)

# Sectors where current-ratio / Altman-style balance-sheet tests do not apply.
FINANCIAL_SECTORS = {"Financial Services"}

SUFFIX_COUNTRY = {
    ".SA": "Brazil",
    ".L": "United Kingdom",
    ".DE": "Germany",
    ".F": "Germany",
    ".PA": "France",
    ".T": "Japan",
    ".TO": "Canada",
    ".V": "Canada",
}


def all_universe_entries() -> list[tuple[str, str, str, str]]:
    """Return (ticker, name, sector, country) for every stock in the universe."""
    return [(ticker, name, sector, country) for country, stocks in UNIVERSE.items() for ticker, (name, sector) in stocks.items()]


def lookup(ticker: str) -> tuple[str, str, str] | None:
    """Return (name, sector, country) for a universe ticker."""
    for country, stocks in UNIVERSE.items():
        if ticker in stocks:
            name, sector = stocks[ticker]
            return name, sector, country
    return None


def country_for_ticker(ticker: str) -> str:
    entry = lookup(ticker)
    if entry:
        return entry[2]
    upper = ticker.upper()
    for suffix, country in SUFFIX_COUNTRY.items():
        if upper.endswith(suffix):
            return country
    return "United States"


def filter_universe(countries: list[str] | None, sectors: list[str] | None) -> list[str]:
    tickers = []
    for ticker, _name, sector, country in all_universe_entries():
        if countries and country not in countries:
            continue
        if sectors and sector not in sectors:
            continue
        tickers.append(ticker)
    return tickers


def peers_for(ticker: str, sector: str, country: str, limit: int = 6) -> list[str]:
    """Same-sector competitors, preferring the same country, then other markets."""
    same_country = [t for t, _n, s, c in all_universe_entries() if s == sector and c == country and t != ticker]
    others = [t for t, _n, s, c in all_universe_entries() if s == sector and c != country and t != ticker]
    return (same_country + others)[:limit]
