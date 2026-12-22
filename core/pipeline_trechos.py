"""
Gera os trechos vetorizados dos artigos que ganharam texto completo. Estrategia (decisao MKI-32):
  * o vetor do ARTIGO (mi.embeddings) continua sendo titulo + resumo (o resumo agora vem do texto
    completo), o que mantem mi.buscar_similares e o chat funcionando como antes;
  * alem disso cada artigo e dividido em trechos de ~1.000 caracteres (core/chunker.py, ate 12),
    cada um com seu vetor e5 em mi.artigos_trechos. O chat busca nos trechos e cita o paragrafo
    que respondeu a pergunta; nao ha truncamento a 512 tokens.
Compativel com Python 3.8+
"""

import os
from typing import Optional

from loguru import logger

from core.chunker import dividir_trechos

LIMITE_PADRAO = 300
LOTE_PADRAO = 20


def gerar_trechos_pendentes(limite=None, score_min=None, lote=LOTE_PADRAO):
    # type: (Optional[int], Optional[int], int) -> int
    """Divide e vetoriza ate `limite` artigos (padrao MI_TRECHOS_LIMITE_EXEC, 300; 0 = todos).
    Devolve quantos artigos ficaram com trechos."""
    from embeddings.generator import NOME_MODELO, gerar_embeddings
    from core.trechos_repo import buscar_artigos_sem_trechos, salvar_trechos

    if limite is None:
        limite = int(os.getenv("MI_TRECHOS_LIMITE_EXEC", LIMITE_PADRAO))
    if score_min is None:
        score_min = int(os.getenv("MI_SCORE_MIN_EMBEDDING", 4))
    feitos, tentados = 0, 0
    while limite <= 0 or tentados < limite:
        pedido = lote if limite <= 0 else min(lote, limite - tentados)
        artigos = buscar_artigos_sem_trechos(score_min=score_min, limite=pedido)
        if not artigos:
            break
        tentados += len(artigos)
        feitos_lote = 0
        for a in artigos:
            trechos = dividir_trechos(a["texto_completo"])
            if not trechos:
                continue
            try:
                vetores = gerar_embeddings(trechos, "passage")
                salvar_trechos(a["id"], trechos, vetores, NOME_MODELO)
                feitos_lote += 1
            except Exception as e:
                logger.error("Trechos do artigo %s falharam: %s", a.get("id"), e)
        feitos += feitos_lote
        logger.info("  %d/%d artigos com trechos vetorizados...", feitos, tentados)
        if feitos_lote == 0:  # evita laco infinito sobre os mesmos artigos
            break
    logger.info("Trechos concluidos: %d artigos.", feitos)
    return feitos
