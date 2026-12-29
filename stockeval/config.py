"""Static configuration: stock universe, country macro references and sector traits.

Macro reference values are the latest official figures known when they were last
reviewed (see each value's date). At run time the app fetches live data where a
free official source exists (``stockeval.data.macro_live``) and, field by field,
keeps whichever observation is newer. Every value can be overridden in the sidebar.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

MACRO_REFERENCE_DATE = "2026-12-10"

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
    # Observation date of each reference value (ISO): when the rate took effect,
    # the yield was quoted, or the first day of the CPI reference month.
    as_of: dict[str, str] = field(default_factory=dict)
    emerging: bool = False


def _dates(policy: str, long_yield: str, cpi: str) -> dict[str, str]:
    return {"policy_rate": policy, "long_term_yield": long_yield, "inflation": cpi}


# Reviewed 2026-12-10. Sources: Fed (target range 4.00-4.25%, 9 Dec), Copom (Selic 13.75%, 9 Dec),
# BoE (Bank Rate 4%, 5 Nov), ECB (deposit rate 2.50%, held 29 Oct), BoJ (1.25% since Sep),
# Bank of Canada (2.75%, 9 Dec); CPI from BLS, IBGE, ONS, Destatis, INSEE, Statistics Japan
# and Statistics Canada; 10y yields from FRED, Trading Economics, Tradeweb and the Bank of Canada.
COUNTRIES: dict[str, CountryConfig] = {
    "United States": CountryConfig(
        "United States", "USD", "^GSPC", 0.04125, 0.0492, 0.037, _dates("2026-12-10", "2026-12-09", "2026-11-01")
    ),
    "Brazil": CountryConfig(
        "Brazil", "BRL", "^BVSP", 0.1375, 0.153, 0.0463, _dates("2026-12-10", "2026-11-12", "2026-10-01"), emerging=True
    ),
    "United Kingdom": CountryConfig(
        "United Kingdom", "GBP", "^FTSE", 0.04, 0.053, 0.036, _dates("2026-11-05", "2026-10-28", "2026-10-01")
    ),
    "Germany": CountryConfig("Germany", "EUR", "^GDAXI", 0.025, 0.0321, 0.026, _dates("2026-09-16", "2026-12-08", "2026-11-01")),
    "France": CountryConfig("France", "EUR", "^FCHI", 0.025, 0.0465, 0.029, _dates("2026-09-16", "2026-11-30", "2026-11-01")),
    "Japan": CountryConfig("Japan", "JPY", "^N225", 0.0125, 0.0287, 0.023, _dates("2026-09-01", "2026-11-19", "2026-10-01")),
    "Canada": CountryConfig("Canada", "CAD", "^GSPTSE", 0.0275, 0.0379, 0.031, _dates("2026-12-10", "2026-12-01", "2026-10-01")),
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
        "PETR4.SA": ("Petrobras", "Energy"),
        "ITUB4.SA": ("Itaú Unibanco", "Financial Services"),
        "VALE3.SA": ("Vale", "Basic Materials"),
        "ABEV3.SA": ("Ambev", "Consumer Defensive"),
        "WEGE3.SA": ("WEG", "Industrials"),
        "BPAC11.SA": ("BTG Pactual", "Financial Services"),
        "BBDC4.SA": ("Bradesco", "Financial Services"),
        "SANB11.SA": ("Santander Brasil", "Financial Services"),
        "ITSA4.SA": ("Itaúsa", "Financial Services"),
        "AXIA3.SA": ("Axia Energia (Eletrobras)", "Utilities"),
        "VIVT3.SA": ("Telefônica Brasil (Vivo)", "Communication Services"),
        "KLBN11.SA": ("Klabin", "Basic Materials"),
        "SBSP3.SA": ("Sabesp", "Utilities"),
        "JBSS32.SA": ("JBS", "Consumer Defensive"),
        "BBAS3.SA": ("Banco do Brasil", "Financial Services"),
        "EMBJ3.SA": ("Embraer", "Industrials"),
        "RDOR3.SA": ("Rede D'Or", "Healthcare"),
        "B3SA3.SA": ("B3", "Financial Services"),
        "BBSE3.SA": ("BB Seguridade", "Financial Services"),
        "SUZB3.SA": ("Suzano", "Basic Materials"),
        "CXSE3.SA": ("Caixa Seguridade", "Financial Services"),
        "TIMS3.SA": ("TIM Brasil", "Communication Services"),
        "ENEV3.SA": ("Eneva", "Utilities"),
        "GGBR4.SA": ("Gerdau", "Basic Materials"),
        "CPFE3.SA": ("CPFL Energia", "Utilities"),
        "PRIO3.SA": ("PRIO", "Energy"),
        "CPLE3.SA": ("Copel", "Utilities"),
        "EQTL3.SA": ("Equatorial", "Utilities"),
        "VBBR3.SA": ("Vibra Energia", "Energy"),
        "EGIE3.SA": ("Engie Brasil", "Utilities"),
        "UGPA3.SA": ("Ultrapar", "Energy"),
        "MOTV3.SA": ("Motiva", "Industrials"),
        "CMIG4.SA": ("Cemig", "Utilities"),
        "RENT3.SA": ("Localiza", "Industrials"),
        "RAIL3.SA": ("Rumo", "Industrials"),
        "RADL3.SA": ("Raia Drogasil", "Healthcare"),
        "PSSA3.SA": ("Porto Seguro", "Financial Services"),
        "CMIN3.SA": ("CSN Mineração", "Basic Materials"),
        "MBRF3.SA": ("MBRF (Marfrig + BRF)", "Consumer Defensive"),
        "CSMG3.SA": ("Copasa", "Utilities"),
        "ISAE4.SA": ("ISA Energia", "Utilities"),
        "TOTS3.SA": ("TOTVS", "Technology"),
        "ALUP11.SA": ("Alupar", "Utilities"),
        "ENGI11.SA": ("Energisa", "Utilities"),
        "HYPE3.SA": ("Hypera", "Healthcare"),
        "GOAU4.SA": ("Metalúrgica Gerdau", "Basic Materials"),
        "MULT3.SA": ("Multiplan", "Real Estate"),
        "ALOS3.SA": ("Allos", "Real Estate"),
        "TAEE11.SA": ("Taesa", "Utilities"),
        "ASAI3.SA": ("Assaí", "Consumer Defensive"),
        "CSAN3.SA": ("Cosan", "Energy"),
        "AURE3.SA": ("Auren Energia", "Utilities"),
        "FLRY3.SA": ("Fleury", "Healthcare"),
        "SAPR11.SA": ("Sanepar", "Utilities"),
        "SLCE3.SA": ("SLC Agrícola", "Consumer Defensive"),
        "CURY3.SA": ("Cury", "Real Estate"),
        "LREN3.SA": ("Lojas Renner", "Consumer Cyclical"),
        "MGLU3.SA": ("Magazine Luiza", "Consumer Cyclical"),
        "CYRE3.SA": ("Cyrela", "Real Estate"),
        "ABCB4.SA": ("Banco ABC Brasil", "Financial Services"),
        "JHSF3.SA": ("JHSF", "Real Estate"),
        "BRAP4.SA": ("Bradespar", "Financial Services"),
        "USIM5.SA": ("Usiminas", "Basic Materials"),
        "BRSR6.SA": ("Banrisul", "Financial Services"),
        "BRAV3.SA": ("Brava Energia", "Energy"),
        "SMTO3.SA": ("São Martinho", "Consumer Defensive"),
        "NATU3.SA": ("Natura", "Consumer Defensive"),
        "MDIA3.SA": ("M. Dias Branco", "Consumer Defensive"),
        "INTB3.SA": ("Intelbras", "Technology"),
        "DIRR3.SA": ("Direcional", "Real Estate"),
        "IRBR3.SA": ("IRB(Re)", "Financial Services"),
        "UNIP6.SA": ("Unipar", "Basic Materials"),
        "ECOR3.SA": ("EcoRodovias", "Industrials"),
        "CSNA3.SA": ("CSN", "Basic Materials"),
        "DXCO3.SA": ("Dexco", "Basic Materials"),
        "POMO4.SA": ("Marcopolo", "Industrials"),
        "COGN3.SA": ("Cogna", "Consumer Defensive"),
        "VIVA3.SA": ("Vivara", "Consumer Cyclical"),
        "VAMO3.SA": ("Vamos", "Industrials"),
        "RAIZ4.SA": ("Raízen", "Energy"),
        "RECV3.SA": ("PetroReconcavo", "Energy"),
        "AZZA3.SA": ("Azzas 2154", "Consumer Cyclical"),
        "SIMH3.SA": ("Simpar", "Industrials"),
        "TUPY3.SA": ("Tupy", "Industrials"),
        "EZTC3.SA": ("EZTEC", "Real Estate"),
        "MRVE3.SA": ("MRV", "Real Estate"),
        "YDUQ3.SA": ("Yduqs", "Consumer Defensive"),
        "PCAR3.SA": ("GPA", "Consumer Defensive"),
        "MOVI3.SA": ("Movida", "Industrials"),
        "HAPV3.SA": ("Hapvida", "Healthcare"),
        "BRKM5.SA": ("Braskem", "Basic Materials"),
        "CAML3.SA": ("Camil", "Consumer Defensive"),
        "MATD3.SA": ("Mater Dei", "Healthcare"),
        "LWSA3.SA": ("Locaweb", "Technology"),
        "LOGG3.SA": ("LOG Commercial Properties", "Real Estate"),
        "RAPT4.SA": ("Randoncorp", "Industrials"),
        "SBFG3.SA": ("Grupo SBF", "Consumer Cyclical"),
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


# Approximate market capitalization in USD billions, used to rank "largest companies" before any
# data is downloaded. Live mode can refresh it (YahooProvider.get_market_caps). Brazil lists one
# share class per company (the most liquid one) so a company is never counted twice.
MARKET_CAP_REFERENCE_DATE = "2026-12-29"
MARKET_CAP_REFERENCE: dict[str, float] = {
    "PETR4.SA": 100.5,
    "ITUB4.SA": 76.6,
    "VALE3.SA": 41.5,
    "ABEV3.SA": 40.9,
    "WEGE3.SA": 34.9,
    "BPAC11.SA": 32.5,
    "BBDC4.SA": 28.3,
    "SANB11.SA": 25.9,
    "ITSA4.SA": 25.5,
    "AXIA3.SA": 21.1,
    "VIVT3.SA": 20.3,
    "KLBN11.SA": 17.4,
    "SBSP3.SA": 17.1,
    "JBSS32.SA": 14.9,
    "BBAS3.SA": 14.7,
    "EMBJ3.SA": 14.3,
    "RDOR3.SA": 14.0,
    "B3SA3.SA": 13.4,
    "BBSE3.SA": 12.6,
    "SUZB3.SA": 10.5,
    "CXSE3.SA": 10.1,
    "TIMS3.SA": 9.2,
    "ENEV3.SA": 9.0,
    "GGBR4.SA": 8.6,
    "CPFE3.SA": 8.6,
    "PRIO3.SA": 8.2,
    "CPLE3.SA": 7.9,
    "EQTL3.SA": 7.6,
    "VBBR3.SA": 6.8,
    "EGIE3.SA": 6.5,
    "UGPA3.SA": 6.0,
    "MOTV3.SA": 5.6,
    "CMIG4.SA": 5.5,
    "RENT3.SA": 5.5,
    "RAIL3.SA": 5.1,
    "RADL3.SA": 4.9,
    "PSSA3.SA": 4.6,
    "CMIN3.SA": 4.5,
    "MBRF3.SA": 4.4,
    "CSMG3.SA": 3.8,
    "ISAE4.SA": 3.2,
    "TOTS3.SA": 3.1,
    "ALUP11.SA": 2.7,
    "ENGI11.SA": 2.7,
    "HYPE3.SA": 2.7,
    "GOAU4.SA": 2.6,
    "MULT3.SA": 2.4,
    "ALOS3.SA": 2.4,
    "TAEE11.SA": 2.3,
    "ASAI3.SA": 2.3,
    "CSAN3.SA": 2.2,
    "AURE3.SA": 2.2,
    "FLRY3.SA": 2.1,
    "SAPR11.SA": 1.8,
    "SLCE3.SA": 1.5,
    "CURY3.SA": 1.5,
    "LREN3.SA": 1.4,
    "MGLU3.SA": 1.4,
    "CYRE3.SA": 1.2,
    "ABCB4.SA": 1.1,
    "JHSF3.SA": 1.1,
    "BRAP4.SA": 1.0,
    "USIM5.SA": 1.0,
    "BRSR6.SA": 0.9,
    "BRAV3.SA": 0.9,
    "SMTO3.SA": 0.9,
    "NATU3.SA": 0.9,
    "MDIA3.SA": 0.9,
    "INTB3.SA": 0.9,
    "DIRR3.SA": 0.9,
    "IRBR3.SA": 0.8,
    "UNIP6.SA": 0.8,
    "ECOR3.SA": 0.8,
    "CSNA3.SA": 0.7,
    "DXCO3.SA": 0.7,
    "POMO4.SA": 0.7,
    "COGN3.SA": 0.6,
    "VIVA3.SA": 0.6,
    "VAMO3.SA": 0.6,
    "RAIZ4.SA": 0.5,
    "RECV3.SA": 0.5,
    "AZZA3.SA": 0.5,
    "SIMH3.SA": 0.5,
    "TUPY3.SA": 0.5,
    "EZTC3.SA": 0.5,
    "MRVE3.SA": 0.5,
    "YDUQ3.SA": 0.4,
    "PCAR3.SA": 0.4,
    "MOVI3.SA": 0.4,
    "HAPV3.SA": 0.4,
    "BRKM5.SA": 0.3,
    "CAML3.SA": 0.3,
    "MATD3.SA": 0.3,
    "LWSA3.SA": 0.3,
    "LOGG3.SA": 0.3,
    "RAPT4.SA": 0.2,
    "SBFG3.SA": 0.1,
    "AAPL": 4995.6,
    "MSFT": 3443.7,
    "NVDA": 3404.4,
    "ORCL": 369.5,
    "ADBE": 80.7,
    "INTC": 310.6,
    "JPM": 827.0,
    "BAC": 325.9,
    "WFC": 239.0,
    "GS": 235.8,
    "JNJ": 623.8,
    "PFE": 152.3,
    "MRK": 340.7,
    "ABBV": 518.3,
    "UNH": 318.3,
    "KO": 408.1,
    "PEP": 192.6,
    "PG": 406.4,
    "WMT": 984.5,
    "COST": 467.3,
    "XOM": 658.4,
    "CVX": 416.0,
    "COP": 162.7,
    "NEE": 176.5,
    "DUK": 100.7,
    "SO": 109.9,
    "CAT": 268.3,
    "HON": 74.5,
    "UPS": 98.3,
    "GOOGL": 3567.2,
    "META": 1863.8,
    "VZ": 212.7,
    "T": 164.9,
    "AMZN": 2963.2,
    "TSLA": 1525.1,
    "HD": 330.8,
    "MCD": 203.1,
    "O": 57.2,
    "PLD": 126.6,
    "SPG": 72.3,
    "LIN": 234.3,
    "NEM": 112.2,
    "FCX": 73.9,
    "HSBA.L": 268.1,
    "BARC.L": 69.7,
    "LLOY.L": 69.2,
    "SHEL.L": 277.7,
    "BP.L": 113.0,
    "AZN.L": 275.7,
    "GSK.L": 99.5,
    "ULVR.L": 140.7,
    "DGE.L": 54.1,
    "BATS.L": 124.2,
    "RIO.L": 126.5,
    "GLEN.L": 72.4,
    "NG.L": 81.7,
    "SSE.L": 41.9,
    "VOD.L": 37.3,
    "BT-A.L": 27.8,
    "SAP.DE": 237.2,
    "IFX.DE": 68.3,
    "ALV.DE": 192.9,
    "DBK.DE": 60.3,
    "MUV2.DE": 80.7,
    "SIE.DE": 216.1,
    "BAS.DE": 46.4,
    "MBG.DE": 40.2,
    "BMW.DE": 36.3,
    "VOW3.DE": 37.0,
    "DTE.DE": 149.1,
    "EOAN.DE": 53.9,
    "RWE.DE": 50.6,
    "BAYN.DE": 58.3,
    "MC.PA": 196.8,
    "OR.PA": 257.5,
    "TTE.PA": 186.3,
    "SAN.PA": 129.0,
    "BNP.PA": 113.4,
    "AIR.PA": 176.5,
    "ENGI.PA": 72.4,
    "CAP.PA": 22.9,
    "7203.T": 256.3,
    "6758.T": 152.4,
    "8035.T": 114.0,
    "6861.T": 116.4,
    "8306.T": 214.2,
    "8316.T": 139.4,
    "9432.T": 90.3,
    "9984.T": 153.3,
    "4502.T": 68.7,
    "8058.T": 116.7,
    "RY.TO": 251.6,
    "TD.TO": 178.1,
    "BNS.TO": 97.4,
    "ENB.TO": 109.8,
    "CNQ.TO": 93.7,
    "SHOP.TO": 231.2,
    "CNR.TO": 73.9,
    "FTS.TO": 30.6,
    "BCE.TO": 19.6,
    "NTR.TO": 31.8,
}


# B3 tickers: four letters plus the share-class number (3 = ON, 4/5/6 = PN, 11 = unit, 32-35 = BDR).
_B3_TICKER = re.compile(r"^[A-Z]{4}(?:3|4|5|6|11|3[2-5])$")

SELECTION_MODES = {
    "largest": "Largest companies",
    "sector": "Companies in selected sectors",
    "sector_leaders": "Largest companies in each sector",
    "manual": "Pick stocks manually",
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


def normalize_ticker(raw: str) -> str:
    """Upper-case a symbol and add Yahoo's ``.SA`` suffix to bare B3 tickers (PETR4 -> PETR4.SA)."""
    ticker = raw.strip().upper()
    if _B3_TICKER.match(ticker):
        return f"{ticker}.SA"
    return ticker


def market_cap(ticker: str, live: dict[str, float] | None = None) -> float:
    """Market cap in USD billions: live value when given, else the reference, else 0.

    Yahoo's quick quote occasionally uses a stale share count (e.g. after a reverse split); a live
    value more than 4x away from the reference is treated as such an error and ignored.
    """
    reference = MARKET_CAP_REFERENCE.get(ticker, 0.0)
    value = (live or {}).get(ticker)
    if value and (not reference or 0.25 <= value / reference <= 4):
        return float(value)
    return reference


def rank_by_size(tickers: list[str], live: dict[str, float] | None = None) -> list[str]:
    return sorted(tickers, key=lambda t: market_cap(t, live), reverse=True)


def select_stocks(
    mode: str,
    countries: list[str] | None,
    sectors: list[str] | None = None,
    top_n: int = 10,
    per_sector: int = 2,
    live_caps: dict[str, float] | None = None,
) -> list[str]:
    """Pick tickers from the universe.

    * ``largest`` — the ``top_n`` largest companies (optionally only in ``sectors``);
    * ``sector`` — every company in ``sectors``, largest first;
    * ``sector_leaders`` — the ``per_sector`` largest companies of each sector (all sectors
      when ``sectors`` is empty);
    * ``manual`` — the whole filtered universe, largest first (the caller lets the user pick).
    """
    pool = rank_by_size(filter_universe(countries, sectors), live_caps)
    if mode == "largest":
        return pool[:top_n]
    if mode == "sector_leaders":
        picked: list[str] = []
        counts: dict[str, int] = {}
        for ticker in pool:
            sector = lookup(ticker)[1]
            if counts.get(sector, 0) < per_sector:
                picked.append(ticker)
                counts[sector] = counts.get(sector, 0) + 1
        return picked
    if mode in ("sector", "manual"):
        return pool
    raise ValueError(f"Unknown selection mode: {mode}")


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
    same_country = rank_by_size([t for t, _n, s, c in all_universe_entries() if s == sector and c == country and t != ticker])
    others = rank_by_size([t for t, _n, s, c in all_universe_entries() if s == sector and c != country and t != ticker])
    return (same_country + others)[:limit]
