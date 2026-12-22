"""
Coleta das series ativas de uma frequencia ('D' ou 'M'). Um provedor que falha nao derruba os
outros; a execucao falha no final, com a lista. Compativel com Python 3.8+
"""

from datetime import date
from typing import Dict, Optional

import requests
from loguru import logger

from core import series_fontes, series_repo


def coletar_series(frequencia, sessao=None, hoje=None):
    # type: (str, Optional[requests.Session], Optional[date]) -> Dict[str, int]
    sessao = sessao or requests.Session()
    hoje = hoje or date.today()
    por_provedor = {}  # type: Dict[str, list]
    for serie in series_repo.listar_ativas(frequencia):
        por_provedor.setdefault(serie["provedor"], []).append(serie)

    gravados, falhas = {}, []
    for provedor, series in por_provedor.items():
        try:
            valores = series_fontes.BUSCADORES[provedor](sessao, [s["codigo"] for s in series], hoje)
        except Exception as exc:
            logger.error("Series {}: falha na coleta: {}", provedor, exc)
            falhas.append("%s (%s)" % (provedor, type(exc).__name__))
            continue
        for serie in series:
            pontos = valores.get(serie["codigo"])
            if not pontos:
                falhas.append("%s (sem dado)" % serie["slug"])
                continue
            gravados[serie["slug"]] = series_repo.salvar_valores(serie["id"], pontos)
            logger.info("Serie {}: ultimo {} = {} ({} novos/revisados)", serie["slug"],
                        pontos[-1][0], pontos[-1][1], gravados[serie["slug"]])
    if falhas:
        raise RuntimeError("Coleta de series com falha: " + ", ".join(falhas))
    return gravados
