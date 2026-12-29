"""Interface languages: English (source) and Brazilian Portuguese.

The analysis modules always produce English text. Translation happens when the text is
displayed, so switching the language never requires re-running an analysis:

* ``t(text, **params)`` — interface strings written in the app; the English text is the key.
* ``tr(text)`` — text produced by the analysis modules (signal names, values, comments and
  summaries). Fixed phrases come from ``PHRASES``; text with numbers or names in it is matched
  against ``PATTERNS``; summaries are translated sentence by sentence.

In Portuguese, numbers are also written the Brazilian way (1.234,56; 12,3%; 4,5 bi).
"""

from __future__ import annotations

import re
from contextvars import ContextVar

LANGUAGES = {"en": "English", "pt": "Português"}
DEFAULT_LANGUAGE = "en"

_language: ContextVar[str] = ContextVar("language", default=DEFAULT_LANGUAGE)


def set_language(language: str) -> None:
    _language.set(language if language in LANGUAGES else DEFAULT_LANGUAGE)


def get_language() -> str:
    return _language.get()


def bound(func):
    """Wrap ``func`` so it always runs in the language that is current now.

    Streamlit may call a widget's ``format_func`` outside the script run (and its context).
    """
    language = get_language()

    def call(value):
        token = _language.set(language)
        try:
            return func(value)
        finally:
            _language.reset(token)

    return call


# ----------------------------------------------------------------------------- vocabulary

SECTORS_PT = {
    "Basic Materials": "Materiais básicos",
    "Communication Services": "Comunicações",
    "Consumer Cyclical": "Consumo cíclico",
    "Consumer Defensive": "Consumo não cíclico",
    "Energy": "Energia",
    "Financial Services": "Financeiro",
    "Healthcare": "Saúde",
    "Industrials": "Bens industriais",
    "Real Estate": "Imobiliário",
    "Technology": "Tecnologia",
    "Utilities": "Utilidade pública",
}

COUNTRIES_PT = {
    "United States": "Estados Unidos",
    "Brazil": "Brasil",
    "United Kingdom": "Reino Unido",
    "Germany": "Alemanha",
    "France": "França",
    "Japan": "Japão",
    "Canada": "Canadá",
}

# Analysis output and domain vocabulary (exact matches).
PHRASES: dict[str, str] = {
    **SECTORS_PT,
    **COUNTRIES_PT,
    # objectives, verdicts, components
    "Short-term trading": "Operações de curto prazo",
    "Long-term value investing": "Investimento em valor de longo prazo",
    "Dividend income": "Renda com dividendos",
    "Chart-based growth potential": "Potencial de crescimento pelo gráfico",
    "Strong fit": "Muito adequada",
    "Good fit": "Adequada",
    "Neutral": "Neutra",
    "Weak fit": "Pouco adequada",
    "Poor fit": "Inadequada",
    "Insufficient data": "Dados insuficientes",
    "Fundamentals": "Fundamentos",
    "Graham value": "Valor (Graham)",
    "Dividends": "Dividendos",
    "Technical momentum": "Momento técnico",
    "Growth potential": "Potencial de crescimento",
    "Peer comparison": "Comparação com concorrentes",
    "Macro environment": "Ambiente macroeconômico",
    "News sentiment": "Sentimento das notícias",
    # selection modes
    "Largest companies": "Maiores empresas",
    "Companies in selected sectors": "Empresas dos setores escolhidos",
    "Largest companies in each sector": "Maiores empresas de cada setor",
    "Pick stocks manually": "Escolher ações manualmente",
    # Graham criteria
    "Adequate size": "Porte adequado",
    "Strong financial condition": "Situação financeira sólida",
    "Earnings stability": "Estabilidade dos lucros",
    "Dividend record": "Histórico de dividendos",
    "Earnings growth": "Crescimento dos lucros",
    "Moderate P/E": "P/L moderado",
    "Moderate P/B": "P/VP moderado",
    # Piotroski tests
    "Positive net income": "Lucro líquido positivo",
    "Positive operating cash flow": "Fluxo de caixa operacional positivo",
    "Improving ROA": "ROA em melhora",
    "Cash flow exceeds net income (accrual quality)": "Caixa operacional acima do lucro (qualidade do lucro)",
    "Lower long-term leverage": "Menor alavancagem de longo prazo",
    "Improving current ratio": "Liquidez corrente em melhora",
    "No share dilution": "Sem diluição de ações",
    "Improving gross margin": "Margem bruta em melhora",
    "Improving asset turnover": "Giro do ativo em melhora",
    # news
    "Earnings": "Resultados",
    "Guidance": "Projeções",
    "M&A": "Fusões e aquisições",
    "Legal & regulatory": "Jurídico e regulatório",
    "Analyst rating": "Recomendação de analistas",
    "Capital return": "Remuneração ao acionista",
    "Management": "Gestão",
    "Product & operations": "Produtos e operações",
    "Macro & market": "Macro e mercado",
    "General": "Geral",
    "Positive": "Positiva",
    "Negative": "Negativa",
    "High": "Alto",
    "Medium": "Médio",
    "Low": "Baixo",
    # signal names
    "Adequate size (market cap ≥ USD 2B)": "Porte adequado (valor de mercado ≥ USD 2 bi)",
    "Strong financial condition (current ratio ≥ 2, D/E ≤ 1)": "Situação financeira sólida (liquidez corrente ≥ 2, D/PL ≤ 1)",
    "Earnings stability (no losses)": "Estabilidade dos lucros (sem prejuízos)",
    "Dividend record (20 years uninterrupted)": "Histórico de dividendos (20 anos sem interrupção)",
    "Earnings growth (≥ 2.9% a year)": "Crescimento dos lucros (≥ 2.9% ao ano)",
    "Moderate P/E (≤ 15)": "P/L moderado (≤ 15)",
    "Moderate P/B (≤ 1.5 or P/E × P/B ≤ 22.5)": "P/VP moderado (≤ 1.5 ou P/L × P/VP ≤ 22.5)",
    "Margin of safety vs Graham Number": "Margem de segurança vs Número de Graham",
    "Margin of safety vs Graham formula": "Margem de segurança vs fórmula de Graham",
    "Return on equity": "Retorno sobre o patrimônio (ROE)",
    "Return on assets": "Retorno sobre os ativos (ROA)",
    "Net margin": "Margem líquida",
    "Operating margin": "Margem operacional",
    "Debt to equity": "Dívida / patrimônio",
    "Current ratio": "Liquidez corrente",
    "Net cash (debt)": "Caixa líquido (dívida)",
    "Free-cash-flow yield": "Rendimento do fluxo de caixa livre",
    "Revenue growth (YoY)": "Crescimento da receita (anual)",
    "Earnings growth (YoY)": "Crescimento dos lucros (anual)",
    "P/E": "P/L",
    "P/B": "P/VP",
    "Forward P/E": "P/L projetado",
    "PEG ratio": "Índice PEG",
    "Analyst target upside": "Potencial até o preço-alvo dos analistas",
    "Dividend yield": "Dividend yield",
    "Piotroski F-Score": "Piotroski F-Score",
    "Altman Z-Score": "Altman Z-Score",
    "EV / EBITDA": "EV / EBITDA",
    "Yield spread vs 10y government bond": "Prêmio do dividend yield sobre o título de 10 anos",
    "Payout ratio": "Payout",
    "Free-cash-flow coverage": "Cobertura pelo fluxo de caixa livre",
    "Dividend growth (5y CAGR)": "Crescimento dos dividendos (CAGR 5 anos)",
    "Years paying dividends": "Anos pagando dividendos",
    "Consecutive years without a cut": "Anos consecutivos sem corte",
    "Yield vs 5y average": "Dividend yield vs média de 5 anos",
    "Price history": "Histórico de preços",
    "Price vs 200-day average": "Preço vs média de 200 dias",
    "50-day vs 200-day average": "Média de 50 vs 200 dias",
    "RSI (14)": "IFR (14)",
    "MACD histogram": "Histograma do MACD",
    "1-month return": "Retorno em 1 mês",
    "3-month return": "Retorno em 3 meses",
    "12-1 month momentum": "Momentum 12-1 meses",
    "6-month return vs local index": "Retorno em 6 meses vs índice local",
    "Volume confirmation (10d vs 60d)": "Confirmação por volume (10d vs 60d)",
    "Distance from 52-week high": "Distância da máxima de 52 semanas",
    "Historical trend growth (3y, annualized)": "Crescimento da tendência histórica (3 anos, anualizado)",
    "Trend consistency (R²)": "Consistência da tendência (R²)",
    "Price vs trend line": "Preço vs linha de tendência",
    "Annualized volatility": "Volatilidade anualizada",
    "Max drawdown (3y)": "Queda máxima (3 anos)",
    "Projected median 12-month return": "Retorno mediano projetado em 12 meses",
    "Probability of gain in 12 months": "Probabilidade de ganho em 12 meses",
    "Competitors": "Concorrentes",
    "Interest-rate environment": "Ambiente de juros",
    "Earnings yield vs 10y bond (equity risk premium)": "Earnings yield vs título de 10 anos (prêmio de risco)",
    "Currency trend (6 months vs USD)": "Tendência do câmbio (6 meses vs USD)",
    "US dollar trend (6 months, DXY)": "Tendência do dólar (6 meses, DXY)",
    "Inflation": "Inflação",
    "Recent news": "Notícias recentes",
    "Weighted news sentiment": "Sentimento ponderado das notícias",
    "Positive vs negative headlines": "Manchetes positivas vs negativas",
    "High-impact negative events": "Eventos negativos de alto impacto",
    # peer metric labels
    "EV/EBITDA": "EV/EBITDA",
    "ROE": "ROE",
    "Revenue growth": "Crescimento da receita",
    "Debt/Equity": "Dívida/PL",
    # comments
    "Large companies are more resilient to downturns.": "Empresas grandes resistem melhor a crises.",
    "Current-ratio tests do not apply to banks and insurers.": "Testes de liquidez corrente não se aplicam a bancos e seguradoras.",
    "Graham required current assets of at least twice current liabilities.": (
        "Graham exigia ativo circulante de pelo menos o dobro do passivo circulante."
    ),
    "Graham asked for positive earnings in each of the past 10 years; free data covers fewer years.": (
        "Graham pedia lucro positivo em cada um dos últimos 10 anos; os dados gratuitos cobrem menos anos."
    ),
    "Uninterrupted dividends signal durable earning power.": "Dividendos sem interrupção indicam capacidade de lucro duradoura.",
    "Equivalent to Graham's one-third growth over ten years.": "Equivale ao crescimento de um terço em dez anos pedido por Graham.",
    "Price no more than 15x average earnings.": "Preço de no máximo 15 vezes o lucro médio.",
    "Avoid paying much more than the net assets behind each share.": (
        "Evite pagar muito mais do que o patrimônio por trás de cada ação."
    ),
    "Buffett/Graham favourite: ≥ 15% is excellent.": "Favorito de Buffett e Graham: ≥ 15% é excelente.",
    "Lower leverage means more resilience.": "Menos alavancagem significa mais resiliência.",
    "Owner earnings relative to price.": "Lucro do dono em relação ao preço.",
    "Lynch: PEG below 1 suggests growth at a reasonable price.": "Lynch: PEG abaixo de 1 sugere crescimento a preço razoável.",
    "8-9 strong, 0-2 weak (Piotroski, 2000).": "8-9 forte, 0-2 fraco (Piotroski, 2000).",
    "Bankruptcy-risk model (Altman, 1968).": "Modelo de risco de falência (Altman, 1968).",
    "Consensus mean target price.": "Preço-alvo médio do consenso.",
    "The company pays no regular dividend.": "A empresa não paga dividendos regulares.",
    "Cash return at today's price.": "Retorno em dinheiro ao preço atual.",
    "25-65% leaves room to keep paying through a bad year.": "25-65% deixa folga para continuar pagando num ano ruim.",
    "Dividends funded by cash flow, not debt.": "Dividendos pagos com geração de caixa, não com dívida.",
    "Yield above its own history suggests the stock is cheap relative to its payout.": (
        "Dividend yield acima do próprio histórico sugere ação barata em relação aos proventos."
    ),
    "Décio Bazin: buy only when the average dividend implies the required yield.": (
        "Décio Bazin: compre só quando o dividendo médio implica o rendimento exigido."
    ),
    "Long-term uptrend if above, overextended if far above.": "Tendência de alta de longo prazo se acima; esticada se muito acima.",
    "Above 70 overbought, below 30 oversold.": "Acima de 70 sobrecomprado, abaixo de 30 sobrevendido.",
    "Positive and rising signals bullish momentum.": "Positivo e subindo indica momento de alta.",
    "Jegadeesh & Titman momentum factor.": "Fator momentum de Jegadeesh e Titman.",
    "Relative strength.": "Força relativa.",
    "Rising volume should confirm the price move.": "Volume crescente deve confirmar o movimento do preço.",
    "Slope of the log-price regression.": "Inclinação da regressão do log do preço.",
    "A steady trend is more likely to persist than an erratic one.": "Uma tendência estável tende a persistir mais que uma errática.",
    "Below trend can mean an attractive entry point if the trend holds.": (
        "Abaixo da tendência pode ser um bom ponto de entrada, se a tendência se mantiver."
    ),
    "Monte Carlo simulation of 2,000 paths.": "Simulação de Monte Carlo com 2,000 trajetórias.",
    "Negative multiple: the company is loss-making.": "Múltiplo negativo: a empresa dá prejuízo.",
    "Graham: a stock's earnings yield should beat high-grade bonds.": (
        "Graham: o earnings yield de uma ação deve superar o de títulos de alta qualidade."
    ),
    "A weaker dollar helps US exporters' foreign earnings.": "Um dólar mais fraco ajuda as receitas externas das exportadoras americanas.",
    "Bull markets lift most stocks; cyclicals amplify the effect.": "Mercados em alta levantam a maioria das ações; cíclicas amplificam o efeito.",
    "High inflation erodes real returns and pressures margins.": "Inflação alta corrói o retorno real e pressiona as margens.",
    "VADER + finance lexicon, weighted by recency and event type.": (
        "VADER + léxico financeiro, ponderado por recência e tipo de evento."
    ),
    "Lawsuits, guidance cuts, downgrades and similar events.": "Processos, cortes de projeção, rebaixamentos e eventos parecidos.",
    # values
    "n/a": "n/d",
    "n/a for financials": "n/d para financeiras",
    "none found": "nenhum encontrado",
    # summaries
    "Fundamentals are broadly average.": "Fundamentos na média, de modo geral.",
    "No dividend income: unsuitable for an income objective.": "Sem renda de dividendos: inadequada para um objetivo de renda.",
    "Not enough price history.": "Histórico de preços insuficiente.",
    "No competitors available for comparison.": "Nenhum concorrente disponível para comparação.",
    "No recent news found.": "Nenhuma notícia recente encontrada.",
    # macro sources
    "User override": "Definido pelo usuário",
}

_WORDS = {
    "restrictive": "restritivos",
    "accommodative": "estimulativos",
    "safe": "segura",
    "grey": "cinzenta",
    "distress": "de risco",
    "overbought": "sobrecomprado",
    "oversold": "sobrevendido",
    "neutral": "neutro",
    "uptrend": "tendência de alta",
    "downtrend": "tendência de baixa",
    "weakened": "desvalorizou",
    "strengthened": "valorizou",
    "positive": "positivo",
    "negative": "negativo",
    "live": "ao vivo",
    "reference": "referência",
    "user": "usuário",
}

# (English regex, Portuguese template). Groups named t_* are translated with tr(), l_* are
# comma-separated lists translated item by item, w_* are single words from _WORDS.
PATTERNS: list[tuple[str, str]] = [
    # signal names
    (r"Bazin fair price \(required yield (?P<a>.+)\)", "Preço justo de Bazin (dividend yield exigido {a})"),
    (r"Price CAGR \((?P<a>\d+)y\)", "CAGR do preço ({a} anos)"),
    (r"(?P<t_a>.+) vs peers", "{t_a} vs concorrentes"),
    (r"Market regime \((?P<a>.+)\)", "Regime de mercado ({a})"),
    # comments
    (
        r"(?P<t_a>.+) rate sensitivity (?P<b>\S+); (?P<w_c>\w+) real rates \((?P<d>.+) vs neutral\)\.",
        "Sensibilidade de {t_a} a juros {b}; juros reais {w_c} ({d} vs neutro).",
    ),
    (
        r"(?P<t_a>.+) FX sensitivity (?P<b>\S+) \(exporters gain from a weaker currency\)\.",
        "Sensibilidade de {t_a} ao câmbio {b} (exportadoras ganham com moeda mais fraca).",
    ),
    (r"Graham Number (?P<t_a>\S+) vs price (?P<t_b>\S+)\.", "Número de Graham {t_a} vs preço {t_b}."),
    (
        r"V = EPS × \(8\.5 \+ 2g\) × 4\.4 / Y with g = (?P<a>\S+), Y = (?P<b>\S+)\.",
        "V = LPA × (8.5 + 2g) × 4.4 / Y com g = {a}, Y = {b}.",
    ),
    (
        r"Local 10y yield is (?P<a>\S+); equities must compensate for extra risk\.",
        "O juro local de 10 anos é {a}; ações precisam compensar o risco extra.",
    ),
    # values
    (r"(?P<a>\d+)/(?P<b>\d+) profitable years", "{a}/{b} anos lucrativos"),
    (r"(?P<a>\d+) consecutive years", "{a} anos consecutivos"),
    (r"(?P<a>\S+) \((?P<w_b>safe|grey|distress) zone\)", "{a} (zona {w_b})"),
    (r"(?P<a>\d+)/(?P<b>\d+) tests", "{a}/{b} testes"),
    (r"(?P<a>\S+) \((?P<w_b>overbought|oversold|neutral)\)", "{a} ({w_b})"),
    (r"Golden cross (?P<a>.+)", "Cruz dourada {a}"),
    (r"Death cross (?P<a>.+)", "Cruz da morte {a}"),
    (r"(?P<t_a>\S+) \(median (?P<t_b>\S+)\)", "{t_a} (mediana {t_b})"),
    (r"(?P<a>\S+) \(range (?P<t_b>[^–]+)–(?P<t_c>[^)]+)\)", "{a} (faixa {t_b}–{t_c})"),
    (r"(?P<t_a>\S+) \((?P<t_b>\S+) vs price\)", "{t_a} ({t_b} vs preço)"),
    (r"(?P<a>\d+) days", "{a} dias"),
    (r"Policy (?P<a>\S+), real (?P<b>\S+)", "Básica {a}, real {b}"),
    (r"(?P<a>[A-Z]{3}) (?P<w_b>weakened|strengthened) (?P<c>\S+)", "{a} {w_b} {c}"),
    (r"(?P<a>\S+) vs 200-day average, 6m (?P<b>\S+)", "{a} vs média de 200 dias, 6m {b}"),
    (r"(?P<a>\d+) positive / (?P<b>\d+) negative of (?P<c>\d+)", "{a} positivas / {b} negativas de {c}"),
    (r"CR (?P<t_a>\S+) · D/E (?P<t_b>\S+)", "LC {t_a} · D/PL {t_b}"),
    (r"P/B (?P<t_a>\S+) · P/E×P/B (?P<t_b>\S+)", "P/VP {t_a} · P/L×P/VP {t_b}"),
    (r"USD (?P<t_a>\S+)", "USD {t_a}"),
    (r"(?P<t_a>\S+) vs (?P<t_b>\S+)", "{t_a} vs {t_b}"),
    # summary sentences
    (r"Strengths: (?P<l_a>.+)\.", "Pontos fortes: {l_a}."),
    (r"Weaknesses: (?P<l_a>.+)\.", "Pontos fracos: {l_a}."),
    (
        r"Yield (?P<t_a>\S+) \((?P<t_b>\S+) over the 10y bond\), payout (?P<t_c>\S+), (?P<d>\d+) years of payments, "
        r"Bazin fair price (?P<t_e>\S+)\.",
        "Dividend yield {t_a} ({t_b} acima do título de 10 anos), payout {t_c}, {d} anos de pagamentos, "
        "preço justo de Bazin {t_e}.",
    ),
    (
        r"Price is in a long-term (?P<w_a>uptrend|downtrend); RSI (?P<w_b>\w+); 3-month return (?P<t_c>\S+)\.",
        "O preço está em {w_a} de longo prazo; IFR {w_b}; retorno em 3 meses {t_c}.",
    ),
    (
        r"Historical trend (?P<a>\S+) a year \(R² (?P<b>\S+)\); simulated 12-month median (?P<c>\S+) "
        r"with (?P<d>\S+) chance of a gain\.",
        "Tendência histórica de {a} ao ano (R² {b}); mediana simulada em 12 meses {c}, com {d} de chance de ganho.",
    ),
    (r"Compared with (?P<a>.+)\.", "Comparada com {a}."),
    (r"Leads on (?P<l_a>.+)\.", "Lidera em {l_a}."),
    (r"Lags on (?P<l_a>.+)\.", "Fica atrás em {l_a}."),
    (
        r"Meets (?P<a>\d+) of (?P<b>\d+) applicable defensive-investor criteria\.",
        "Atende {a} de {b} critérios aplicáveis do investidor defensivo.",
    ),
    (r"Graham Number (?P<t_a>\S+), formula value (?P<t_b>\S+)\.", "Número de Graham {t_a}, valor pela fórmula {t_b}."),
    (
        r"(?P<t_a>[A-Z][\w ]+): policy rate (?P<b>\S+), 10y (?P<c>\S+), inflation (?P<d>\S+) \((?P<w_e>[\w +]+) data\)\.",
        "{t_a}: taxa básica {b}, 10 anos {c}, inflação {d} (dados: {w_e}).",
    ),
    (
        r"(?P<a>\d+) articles analyzed; overall tone is (?P<w_b>\w+) \((?P<c>\S+)\)\.",
        "{a} notícias analisadas; tom geral {w_b} ({c}).",
    ),
    # macro sources
    (r"Reference \(reviewed (?P<a>[\d-]+)\)", "Referência (revisada em {a})"),
]
# Matched against the whole text before it is split into sentences (data-error messages).
WHOLE_PATTERNS: list[tuple[str, str]] = [
    (r"Could not download data for (?P<a>\S+): (?P<b>.+)", "Não foi possível baixar os dados de {a}: {b}"),
    (r"No price history for (?P<a>\S+)\. Check the symbol\.", "Sem histórico de preços para {a}. Verifique o código."),
    (r"(?P<a>[^\s:]+): (?P<t_b>(?:Could not download|No price history).+)", "{a}: {t_b}"),
]
_COMPILED = [(re.compile(rf"(?:{p})"), tpl) for p, tpl in PATTERNS]
_WHOLE = [(re.compile(rf"(?:{p})", re.DOTALL), tpl) for p, tpl in WHOLE_PATTERNS]
_SENTENCES = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9])")


def _words(text: str) -> str:
    return " + ".join(_WORDS.get(w, w) for w in text.split(" + "))


def _fill(match: re.Match[str], template: str) -> str:
    values = {}
    for name, value in match.groupdict().items():
        if name.startswith("t_"):
            values[name] = _translate(value)
        elif name.startswith("l_"):
            values[name] = ", ".join(_translate(item) for item in value.split(", "))
        elif name.startswith("w_"):
            values[name] = _words(value)
        else:
            values[name] = value
    return template.format(**values)


def _translate_one(text: str) -> tuple[str, bool]:
    if text in PHRASES:
        return PHRASES[text], True
    for pattern, template in _COMPILED:
        match = pattern.fullmatch(text)
        if match:
            return _fill(match, template), True
    # Bare numbers such as "12.5B" or "1.3x" need no words translated.
    return text, bool(re.fullmatch(r"[-+]?[\d.,]+[TBMx]?", text)) or not re.search(r"[A-Za-z]", text)


def _translate_full(text: str) -> tuple[str, bool]:
    """Translate sentence by sentence; the flag says whether every sentence was recognized."""
    if not text:
        return text, True
    if text in PHRASES:
        return PHRASES[text], True
    for pattern, template in _WHOLE:
        match = pattern.fullmatch(text)
        if match:
            return _fill(match, template), True
    parts = [_translate_one(sentence) for sentence in _SENTENCES.split(text)]
    return " ".join(p for p, _ok in parts), all(ok for _p, ok in parts)


def _translate(text: str) -> str:
    """English analysis text -> Portuguese, without number localization."""
    return _translate_full(text)[0]


_SUFFIX = re.compile(r"(?<=\d)([TBM])\b")
_NUMBER = re.compile(r"(?<![\w.,])\d{1,3}(?:,\d{3})+(?:\.\d+)?(?!\d)|(?<![\w.,])\d+\.\d+(?!\d)")


def localize_numbers(text: str) -> str:
    """Brazilian number format: 1,234.5 -> 1.234,5 and 4.5B -> 4,5 bi."""
    if get_language() != "pt" or not text:
        return text
    text = _SUFFIX.sub(lambda m: {"T": " tri", "B": " bi", "M": " mi"}[m.group(1)], text)
    return _NUMBER.sub(lambda m: m.group(0).replace(",", "\0").replace(".", ",").replace("\0", "."), text)


def tr(text: str | None) -> str:
    """Translate text produced by the analysis modules into the current language."""
    if text is None:
        return ""
    if get_language() == "en":
        return text
    return localize_numbers(_translate(text))


def untranslated(text: str) -> bool:
    """True when the text has no Portuguese translation (used by tests)."""
    return not _translate_full(text)[1]


# ----------------------------------------------------------------------------- interface strings

UI: dict[str, str] = {
    # page and sidebar
    "StockEval — Independent Stock Analysis": "StockEval — Análise Independente de Ações",
    "Data source": "Fonte de dados",
    "Live — Yahoo Finance & Google News": "Ao vivo — Yahoo Finance e Google News",
    "Demo — synthetic offline data": "Demonstração — dados simulados offline",
    "Demo mode generates deterministic simulated data so the app works without internet access.": (
        "O modo de demonstração gera dados simulados e reproduzíveis, para o app funcionar sem internet."
    ),
    "Investment objective": "Objetivo do investimento",
    "The objective sets how much each analysis contributes to the final score.": (
        "O objetivo define quanto cada análise pesa na nota final."
    ),
    "Stock selection": "Seleção de ações",
    "Countries": "Países",
    "Select": "Selecionar",
    "Size is ranked by market capitalization, converted to US dollars.": (
        "O porte é ordenado pelo valor de mercado, convertido em dólares."
    ),
    "Number of companies": "Número de empresas",
    "Sectors": "Setores",
    "Up to": "Até",
    "Largest companies of the chosen sectors first.": "Primeiro as maiores empresas dos setores escolhidos.",
    "Companies per sector": "Empresas por setor",
    "Only these sectors (optional)": "Só estes setores (opcional)",
    "Rank by current market cap": "Ordenar pelo valor de mercado atual",
    "Off: use reference market caps from {date} (faster).": "Desligado: usa os valores de mercado de referência de {date} (mais rápido).",
    "Ranking companies by current market cap...": "Ordenando as empresas pelo valor de mercado atual...",
    "Stocks": "Ações",
    "Choose options": "Escolha as opções",
    "Pre-filled from the selection above; add or remove stocks freely.": (
        "Preenchido pela seleção acima; adicione ou remova ações à vontade."
    ),
    "Other tickers (comma separated)": "Outros códigos (separados por vírgula)",
    "e.g. NFLX, PETR3, BBDC3, ASML.AS": "ex.: PETR3, BBDC3, NFLX, ASML.AS",
    "Yahoo Finance symbols. Brazilian B3 tickers work without the .SA suffix.": (
        "Códigos do Yahoo Finance. Ações da B3 funcionam sem o sufixo .SA."
    ),
    "Score weights": "Pesos da nota",
    "Defaults for **{objective}**. Weights are normalized automatically.": (
        "Padrão para **{objective}**. Os pesos são normalizados automaticamente."
    ),
    "Macro assumptions": "Premissas macroeconômicas",
    "Current values: official live sources where available (FRED, Banco Central do Brasil, ECB, "
    "Bank of Canada), otherwise reference figures reviewed on {date}. "
    "The newer observation wins. Edit any value to override it.": (
        "Valores atuais: fontes oficiais ao vivo quando disponíveis (FRED, Banco Central do Brasil, BCE, "
        "Banco do Canadá); caso contrário, valores de referência revisados em {date}. "
        "Vale a observação mais recente. Edite qualquer valor para substituí-lo."
    ),
    "Fetching current interest rates and inflation...": "Buscando juros e inflação atuais...",
    "Policy %": "Juro básico %",
    "10y %": "10 anos %",
    "CPI %": "Inflação %",
    "Policy": "Juro básico",
    "10y": "10 anos",
    "CPI": "Inflação",
    "Advanced": "Avançado",
    "Bazin required dividend yield %": "Dividend yield exigido por Bazin %",
    "Competitors per stock": "Concorrentes por ação",
    "Fetch and analyze news": "Buscar e analisar notícias",
    "Run analysis": "Analisar",
    # main
    "Independent, objective-driven stock evaluation — fundamentals, Graham value, dividends, charts, macro and news.": (
        "Avaliação independente de ações conforme o seu objetivo — fundamentos, valor de Graham, dividendos, "
        "gráficos, macroeconomia e notícias."
    ),
    "Analyzing {n} stock(s) and their competitors...": "Analisando {n} ação(ões) e seus concorrentes...",
    "No market data could be downloaded. Yahoo Finance sometimes rate-limits or blocks requests, "
    "especially from cloud servers. Try again in a few minutes, or switch the data source to "
    "**Demo** to explore the app with simulated data.": (
        "Não foi possível baixar dados de mercado. O Yahoo Finance às vezes limita ou bloqueia pedidos, "
        "principalmente de servidores na nuvem. Tente de novo em alguns minutos ou mude a fonte de dados "
        "para **Demonstração** para explorar o app com dados simulados."
    ),
    "Details": "Detalhes",
    "Choose an objective and some stocks in the sidebar, then press **Run analysis**.": (
        "Escolha um objetivo e algumas ações na barra lateral e clique em **Analisar**."
    ),
    "Demo mode: every figure below is **simulated** and does not describe the real company.": (
        "Modo de demonstração: todos os números abaixo são **simulados** e não descrevem a empresa real."
    ),
    "🏆 Ranking": "🏆 Ranking",
    "🔍 Stock detail": "🔍 Detalhes da ação",
    "📊 Chart analysis": "📊 Análise gráfica",
    "📰 News": "📰 Notícias",
    "📘 Methodology": "📘 Metodologia",
    "Stock": "Ação",
    "StockEval is an educational tool. Scores are produced by transparent heuristics on public "
    "data and are **not investment advice**. Always do your own research.": (
        "O StockEval é uma ferramenta educacional. As notas vêm de heurísticas transparentes sobre dados "
        "públicos e **não são recomendação de investimento**. Faça sempre a sua própria análise."
    ),
    # ranking
    "Ranking for {objective}": "Ranking para {objective}",
    "Ticker": "Código",
    "Company": "Empresa",
    "Country": "País",
    "Sector": "Setor",
    "Market cap": "Valor de mercado",
    "Score": "Nota",
    "Verdict": "Veredito",
    "Data coverage": "Cobertura de dados",
    "Overall": "Geral",
    # detail
    "prices in {currency}": "preços em {currency}",
    "Overall score": "Nota geral",
    "Price": "Preço",
    "Key takeaways": "Principais conclusões",
    "Benjamin Graham — defensive investor checklist": "Benjamin Graham — checklist do investidor defensivo",
    "Graham Number": "Número de Graham",
    "Graham formula value": "Valor pela fórmula de Graham",
    "{value} margin": "margem de {value}",
    "Bond yield used (Y)": "Juro do título usado (Y)",
    "Competitor comparison": "Comparação com concorrentes",
    "Piotroski F-Score tests": "Testes do Piotroski F-Score",
    "Market context": "Contexto de mercado",
    "Policy rate": "Taxa básica de juros",
    "10y government yield": "Juro do título público de 10 anos",
    "Real rate": "Juro real",
    "{currency} vs USD (6m)": "{currency} vs USD (6m)",
    "Positive = local currency weakened against the US dollar.": "Positivo = moeda local se desvalorizou frente ao dólar.",
    "Benchmark {index}.": "Índice de referência {index}.",
    "policy rate": "juro básico",
    "long term yield": "juro de 10 anos",
    "inflation": "inflação",
    "Business description": "Descrição da empresa",
    "Signal": "Indicador",
    "Value": "Valor",
    "Why it matters": "Por que importa",
    # charts tab
    "Chart analysis — {ticker}": "Análise gráfica — {ticker}",
    "Window (years)": "Janela (anos)",
    "Show 12-month Monte Carlo projection": "Mostrar projeção de Monte Carlo para 12 meses",
    "Pessimistic (P10)": "Pessimista (P10)",
    "Median (P50)": "Mediana (P50)",
    "Optimistic (P90)": "Otimista (P90)",
    "Probability of gain": "Probabilidade de ganho",
    "Projection: 2,000 geometric-Brownian-motion paths using 3 years of daily volatility and a "
    "drift shrunk 50% towards zero. Past performance does not guarantee future results.": (
        "Projeção: 2.000 trajetórias de movimento browniano geométrico, com 3 anos de volatilidade diária e "
        "tendência reduzida em 50% em direção a zero. Rentabilidade passada não garante rentabilidade futura."
    ),
    # news tab
    "News impact — {name}": "Impacto das notícias — {name}",
    "No recent news was found for this company.": "Nenhuma notícia recente foi encontrada para esta empresa.",
    "Published": "Publicada em",
    "Headline": "Manchete",
    "Publisher": "Veículo",
    "Event type": "Tipo de evento",
    "Sentiment": "Sentimento",
    "Market impact": "Impacto no mercado",
    "Link": "Link",
    "Open": "Abrir",
    "Impact": "Impacto",
    "**Net weighted impact by event type** (positive = supportive news flow)": (
        "**Impacto líquido ponderado por tipo de evento** (positivo = fluxo de notícias favorável)"
    ),
    # charts
    "Overall score (0-100)": "Nota geral (0-100)",
    "Component score (weight in objective)": "Nota do módulo (peso no objetivo)",
    "no data": "sem dados",
    "Volume": "Volume",
    "Bollinger bands": "Bandas de Bollinger",
    "Log trend ({growth}/yr)": "Tendência log ({growth}/ano)",
    "Projection 10-90%": "Projeção 10-90%",
    "Projected median": "Mediana projetada",
    "Histogram": "Histograma",
    "Signal line": "Linha de sinal",
    "Annual dividends per share": "Dividendos anuais por ação",
    "Dividends per share ({currency})": "Dividendos por ação ({currency})",
    "per share": "por ação",
    "Median": "Mediana",
}


def t(text: str, **params) -> str:
    """Translate an interface string written in English and fill its {placeholders}."""
    out = UI.get(text, text) if get_language() == "pt" else text
    return out.format(**params) if params else out


# ----------------------------------------------------------------------------- methodology

METHODOLOGY = {
    "en": """
### How StockEval scores a stock

Each stock is evaluated by eight independent modules. Every module produces a set of signals
scored 0–100; the module score is their weighted mean. The **investment objective** then
decides how much each module counts:

{table}

**Fundamentals** — profitability (ROE, ROA, margins), balance-sheet strength (debt/equity, current
ratio, net cash), cash generation (free-cash-flow yield), growth and valuation multiples
(P/E, forward P/E, EV/EBITDA, PEG), plus the **Piotroski F-Score** and **Altman Z-Score**.

**Graham value** — the seven criteria for the defensive investor from *The Intelligent Investor*
(size, financial condition, earnings stability, dividend record, earnings growth, P/E ≤ 15,
P/B ≤ 1.5 or P/E × P/B ≤ 22.5), the **Graham Number** √(22.5 × EPS × BVPS) and the revised
**Graham formula** V = EPS × (8.5 + 2g) × 4.4 / Y, where Y is the local 10-year yield plus a
1 pp credit spread.

**Dividends** — yield and its spread over the local 10-year bond, payout ratio, free-cash-flow
coverage, dividend growth, payment history and **Décio Bazin's** fair price.

**Technical momentum** — moving averages (50/200), RSI, MACD, 1/3/12-month returns, relative
strength versus the local index, volume confirmation.

**Growth potential** — log-linear trend regression of the price history (growth rate and R²),
deviation from trend, CAGR, volatility, drawdown and a 12-month **Monte Carlo** projection.

**Peer comparison** — percentile ranking against same-sector competitors (same country first).

**Macro environment** — real interest rates weighted by sector rate sensitivity, earnings yield
versus the 10-year bond (equity risk premium), currency trend weighted by sector FX exposure,
market regime of the local index and inflation.

**News sentiment** — headlines from Yahoo Finance and Google News (plus Google News Brasil for
B3 stocks) scored with VADER, finance phrase rules and a Portuguese finance lexicon, weighted
by event type (earnings, guidance, M&A, legal...) and recency (7-day half-life).

When data for a module is missing its weight is redistributed; *data coverage* shows how
complete the inputs were.
""",
    "pt": """
### Como o StockEval avalia uma ação

Cada ação passa por oito módulos independentes. Cada módulo gera um conjunto de indicadores
com nota de 0 a 100; a nota do módulo é a média ponderada deles. O **objetivo do investimento**
define quanto cada módulo pesa:

{table}

**Fundamentos** — rentabilidade (ROE, ROA, margens), solidez do balanço (dívida/patrimônio,
liquidez corrente, caixa líquido), geração de caixa (rendimento do fluxo de caixa livre),
crescimento e múltiplos (P/L, P/L projetado, EV/EBITDA, PEG), além do **Piotroski F-Score** e do
**Altman Z-Score**.

**Valor (Graham)** — os sete critérios do investidor defensivo de *O Investidor Inteligente*
(porte, situação financeira, estabilidade dos lucros, histórico de dividendos, crescimento dos
lucros, P/L ≤ 15, P/VP ≤ 1,5 ou P/L × P/VP ≤ 22,5), o **Número de Graham** √(22,5 × LPA × VPA) e
a **fórmula de Graham** revisada V = LPA × (8,5 + 2g) × 4,4 / Y, em que Y é o juro local de 10
anos mais 1 p.p. de prêmio de crédito.

**Dividendos** — dividend yield e seu prêmio sobre o título local de 10 anos, payout, cobertura
pelo fluxo de caixa livre, crescimento dos dividendos, histórico de pagamentos e o preço justo de
**Décio Bazin**.

**Momento técnico** — médias móveis (50/200), IFR, MACD, retornos de 1/3/12 meses, força relativa
frente ao índice local e confirmação por volume.

**Potencial de crescimento** — regressão log-linear do histórico de preços (taxa de crescimento e
R²), desvio da tendência, CAGR, volatilidade, queda máxima e uma projeção de **Monte Carlo** para
12 meses.

**Comparação com concorrentes** — posição em percentil frente a concorrentes do mesmo setor
(primeiro do mesmo país).

**Ambiente macroeconômico** — juro real ponderado pela sensibilidade do setor a juros, earnings
yield versus o título de 10 anos (prêmio de risco), tendência do câmbio ponderada pela exposição
cambial do setor, regime de mercado do índice local e inflação.

**Sentimento das notícias** — manchetes do Yahoo Finance e do Google News (e do Google News
Brasil para ações da B3) pontuadas com VADER, regras de frases financeiras e um léxico financeiro
em português, ponderadas pelo tipo de evento (resultados, projeções, fusões, processos...) e pela
recência (meia-vida de 7 dias).

Quando faltam dados para um módulo, o peso dele é redistribuído; a *cobertura de dados* mostra
quão completas estavam as informações.
""",
}

TABLE_HEADER = {
    "en": ("Module", "Short-term", "Long-term", "Dividends", "Chart"),
    "pt": ("Módulo", "Curto prazo", "Longo prazo", "Dividendos", "Gráfico"),
}
