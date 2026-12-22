"""
Funcoes das tarefas de texto completo, compartilhadas pelas DAGs de coleta e de backfill
(sem importar Airflow, para testar). Compativel com Python 3.8+
"""

import os
from typing import Any, Dict

from loguru import logger

from core import texto_pipeline


def _inteiro(nome, padrao):
    # type: (str, int) -> int
    try:
        return int(os.getenv(nome, padrao))
    except ValueError:
        return padrao


def baixar_textos_da_coleta(limite=None):
    # type: (int) -> Dict[str, Any]
    """Apos a coleta diaria: baixa o texto dos artigos novos (limite MI_TEXTO_LIMITE_COLETA, 400).
    Nunca levanta: se o download falhar, a classificacao segue com o titulo e o texto entra no
    reprocessamento depois."""
    limite = limite if limite is not None else _inteiro("MI_TEXTO_LIMITE_COLETA", 400)
    try:
        totais = texto_pipeline.baixar_textos_pendentes(limite=limite, lote=100)
        texto_pipeline.registrar_contagem()
        return dict(totais, erro_geral=None)
    except Exception as e:
        logger.error("Download de texto falhou: %s", e)
        return {"ok": 0, "paywall": 0, "erro": 0, "tentados": 0, "erro_geral": str(e)[:200]}


def backfill_baixar(lote, limite, score_min, tempo_max_min):
    # type: (int, int, int, int) -> Dict[str, Any]
    """Historico: baixa em lotes de `lote`, ate `limite` artigos (0 = todos) ou `tempo_max_min`."""
    texto_pipeline.registrar_contagem("Antes do backfill")
    totais = texto_pipeline.baixar_textos_pendentes(
        limite=limite, lote=lote, score_min=score_min, tempo_max_s=tempo_max_min * 60)
    texto_pipeline.registrar_contagem("Depois do backfill")
    return totais
