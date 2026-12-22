"""
Reprocessa com o texto completo os artigos que ja tinham sido classificados so pelo titulo:
reclassifica e resume (cadeia de IA gratuita) e marca com_texto = TRUE; o embedding do artigo
e regerado em seguida por pipeline_embeddings (p.com_texto AND NOT e.com_texto).
Compativel com Python 3.8+
"""

import os
from typing import Any, Dict, List

from loguru import logger

from core import sql
from core.db import get_conn
from core.processador_ia import processar_lote
from core.processados_repo import salvar_lote

LIMITE_PADRAO = 100


def buscar_para_reprocessar(limite=LIMITE_PADRAO, score_min=0):
    # type: (int, int) -> List[Dict[str, Any]]
    """Artigos com texto ok cuja classificacao ainda nao usou o texto (mais relevantes primeiro).
    `limite` 0 = todos."""
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql.consulta("texto_reprocessar"),
                        {"limite": limite if limite and limite > 0 else None, "score_min": score_min})
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, r)) for r in cur.fetchall()]


def reprocessar_com_texto(limite=None, score_min=None):
    # type: (int, int) -> int
    """Reprocessa ate `limite` artigos (padrao MI_REPROC_LIMITE_EXEC, 100). Se a cota gratuita da
    IA acabar o lote para e o resto fica para a proxima execucao. Devolve quantos foram salvos."""
    if limite is None:
        limite = int(os.getenv("MI_REPROC_LIMITE_EXEC", LIMITE_PADRAO))
    if score_min is None:
        score_min = int(os.getenv("MI_SCORE_MIN_EMBEDDING", 4))
    artigos = buscar_para_reprocessar(limite=limite, score_min=score_min)
    if not artigos:
        logger.info("Nenhum artigo com texto novo para reprocessar.")
        return 0
    logger.info("Reprocessando {} artigos com o texto completo...", len(artigos))
    return salvar_lote(processar_lote(artigos))
