"""
Repositorio do texto completo (mi.artigos_texto): fila de artigos a baixar, gravacao do resultado
de cada tentativa e a contagem por fonte. Todo SQL esta em core/queries. Python 3.8+
"""

import os
from typing import Any, Dict, List, Optional

from core import sql
from core.db import get_conn

MAX_TENTATIVAS_PADRAO = 3
HORAS_RETENTATIVA_PADRAO = 6


def max_tentativas():
    # type: () -> int
    try:
        return int(os.getenv("MI_TEXTO_MAX_TENTATIVAS", MAX_TENTATIVAS_PADRAO))
    except ValueError:
        return MAX_TENTATIVAS_PADRAO


def _linhas(cur):
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def buscar_pendentes(limite=200, score_min=0, tentativas_max=None, horas_retentativa=None):
    # type: (int, int, Optional[int], Optional[int]) -> List[Dict[str, Any]]
    """Artigos sem texto: nunca tentados (mais novos primeiro) ou com erro ainda dentro do maximo
    de tentativas e ja passado o intervalo de retentativa. `score_min` filtra os JA classificados
    (artigos ainda nao classificados entram sempre)."""
    params = {"limite": limite, "score_min": score_min,
              "max_tentativas": tentativas_max if tentativas_max is not None else max_tentativas(),
              "horas_retentativa": horas_retentativa if horas_retentativa is not None
              else HORAS_RETENTATIVA_PADRAO}
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql.consulta("texto_pendentes"), params)
            return _linhas(cur)


def salvar_resultado(artigo_id, resultado):
    # type: (Any, Any) -> None
    """Grava o resultado de uma tentativa (insere ou soma uma tentativa)."""
    texto = resultado.texto if resultado.status == "ok" else None
    params = {"artigo_id": str(artigo_id), "status": resultado.status,
              "motivo": resultado.motivo, "url_real": resultado.url_real,
              "dominio": resultado.dominio, "texto": texto, "tamanho": len(texto or "")}
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql.consulta("texto_salvar"), params)
        conn.commit()


def contagem_por_fonte(tentativas_max=None):
    # type: (Optional[int]) -> List[Dict[str, Any]]
    """Por fonte: total, com_texto, paywall, erro (tentativas esgotadas) e pendente."""
    params = {"max_tentativas": tentativas_max if tentativas_max is not None else max_tentativas()}
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql.consulta("texto_contagem_fonte"), params)
            return _linhas(cur)
