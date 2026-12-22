"""
Orquestra o download do texto completo: pega a fila, baixa em paralelo com limite por site,
grava cada resultado e loga a contagem por fonte. Usado pelas DAGs de coleta e de backfill.
Compativel com Python 3.8+
"""

import time
from typing import Callable, Dict, List, Optional

from loguru import logger

from core import baixador_texto, texto_repo


def formatar_contagem(linhas):
    # type: (List[Dict]) -> str
    cab = "%-22s %7s %9s %8s %6s %9s" % ("fonte", "total", "com_texto", "paywall", "erro", "pendente")
    corpo = ["%-22s %7d %9d %8d %6d %9d" % (l["fonte_slug"], l["total"], l["com_texto"],
                                            l["paywall"], l["erro"], l["pendente"]) for l in linhas]
    return "\n".join([cab] + corpo)


def registrar_contagem(titulo="Texto completo por fonte"):
    # type: (str) -> List[Dict]
    """Loga a contagem por fonte (mesma consulta que uma API poderia reutilizar)."""
    linhas = texto_repo.contagem_por_fonte()
    logger.info("{}:\n{}", titulo, formatar_contagem(linhas))
    return linhas


def baixar_textos_pendentes(limite=400, lote=100, score_min=0, tempo_max_s=0, baixar=None):
    # type: (int, int, int, float, Optional[Callable]) -> Dict[str, int]
    """Baixa o texto de ate `limite` artigos (0 = todos), em lotes de `lote`, parando se passar de
    `tempo_max_s` (0 = sem limite). Seguro para rodar de novo: so pega o que ainda falta."""
    inicio = time.monotonic()
    if baixar is None:  # limitador e disjuntor valem para a execucao inteira, nao so para um lote
        limitador, disjuntor = baixador_texto.criar_limitador(), baixador_texto.DisjuntorDominio()
        baixar = lambda arts: baixador_texto.baixar_lote(arts, limitador, disjuntor=disjuntor)  # noqa: E731
    totais = {"ok": 0, "paywall": 0, "erro": 0, "tentados": 0}
    while limite <= 0 or totais["tentados"] < limite:
        if tempo_max_s and time.monotonic() - inicio >= tempo_max_s:
            logger.info("Tempo maximo atingido; o resto fica para a proxima execucao.")
            break
        pedido = lote if limite <= 0 else min(lote, limite - totais["tentados"])
        artigos = texto_repo.buscar_pendentes(limite=pedido, score_min=score_min)
        if not artigos:
            break
        # embaralha por fonte para que sites diferentes andem em paralelo
        for artigo, res in baixar(_intercalar(artigos)):
            texto_repo.salvar_resultado(artigo["id"], res)
            totais[res.status] += 1
            totais["tentados"] += 1
        logger.info("  texto: {} tentados (ok {}, paywall {}, erro {})",
                    totais["tentados"], totais["ok"], totais["paywall"], totais["erro"])
    return totais


def _intercalar(artigos):
    # type: (List[Dict]) -> List[Dict]
    """Round-robin por fonte, mantendo a ordem dentro de cada uma."""
    filas = {}  # type: Dict[str, List[Dict]]
    for a in artigos:
        filas.setdefault(a.get("fonte_slug", ""), []).append(a)
    saida = []  # type: List[Dict]
    while any(filas.values()):
        for f in filas.values():
            if f:
                saida.append(f.pop(0))
    return saida
