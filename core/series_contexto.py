"""
Bloco numerico do chat: quando a pergunta cita um insumo coberto por serie (sinonimos em
mi.serie_sinonimo), monta ultimo valor, variacoes, volatilidade, fonte e data (mi.v_serie_resumo).
Sem a migracao 007 ou com o banco fora, o chat segue so com as noticias. Python 3.8+
"""

import re
import unicodedata
from typing import Any, Dict, List, Optional

from loguru import logger

from core import series_repo

MAX_SERIES = 8

INSTRUCAO_SERIES = (
    "O contexto traz SERIES NUMERICAS. Para tendencia ou probabilidade, apoie-se nelas e nos artigos, "
    "citando [Serie: nome], a data e a fonte. Se der uma probabilidade, diga que e uma estimativa "
    "qualitativa, em que se baseia (variacoes, volatilidade, frequencia historica de alta, noticias) e "
    "seus limites; frequencia historica nao e previsao. Repita a limitacao de cada serie usada e nunca "
    "apresente preco de importacao ou indice estrangeiro como preco do mercado brasileiro."
)


def normalizar(texto):
    # type: (Optional[str]) -> str
    sem_acento = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode("ascii")
    return " " + re.sub(r"[^a-z0-9]+", " ", sem_acento.lower()).strip() + " "


def series_da_pergunta(pergunta, resumos):
    # type: (str, List[Dict[str, Any]]) -> List[Dict[str, Any]]
    """Series com algum sinonimo (palavra inteira) na pergunta, na ordem: mais sinonimos primeiro."""
    texto = normalizar(pergunta)
    achadas = [(sum(normalizar(t) in texto for t in r["sinonimos"]), r) for r in resumos]
    achadas.sort(key=lambda p: -p[0])  # estavel: empate mantem a ordem por slug
    return [r for n, r in achadas if n][:MAX_SERIES]


def _br(valor, casas=2):
    texto = "{:,.{c}f}".format(valor, c=casas)
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


def _pct(valor):
    return "s/d" if valor is None else ("+" if valor > 0 else "") + _br(valor, 1) + "%"


def formatar_serie(r):
    # type: (Dict[str, Any]) -> str
    acumulado = " (acumulado)" if r["tipo_valor"] == "variacao" else ""
    linhas = [
        "[Serie: %s]" % r["nome"],
        "Ultimo: %s %s em %s | Fonte: %s (%s)" % (
            _br(float(r["valor"])), r["unidade"],
            r["data_ref"].strftime("%d/%m/%Y" if r["frequencia"] == "D" else "%m/%Y"),
            r["provedor"], r["url_fonte"]),
        "Variacao%s 3 meses: %s | 6 meses: %s | 12 meses: %s" % (
            acumulado, _pct(r["var_3m"]), _pct(r["var_6m"]), _pct(r["var_12m"])),
    ]
    if r["volatilidade_12m"] is not None:
        linhas.append("Volatilidade mensal (12 meses): %s pontos percentuais" % _br(r["volatilidade_12m"], 1))
    if r["altas_6m_pct"] is not None:
        linhas.append("Frequencia historica: subiu em %s%% das %d janelas de 6 meses dos ultimos 5 anos" % (
            _br(r["altas_6m_pct"], 0), r["janelas_6m"]))
    if r["limitacao"]:
        linhas.append("Limitacao: %s" % r["limitacao"])
    return "\n".join(linhas)


def bloco_series(pergunta):
    # type: (str) -> str
    """Texto para o contexto; vazio quando nenhuma serie se aplica."""
    try:
        resumos = series_repo.listar_resumos()
    except Exception as exc:
        logger.warning("Series indisponiveis para o chat: {}", exc)
        return ""
    return "\n\n".join(formatar_serie(r) for r in series_da_pergunta(pergunta, resumos))
