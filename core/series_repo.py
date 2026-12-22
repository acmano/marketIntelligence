"""Persistencia das series numericas (mi.serie / mi.serie_valor / mi.v_serie_resumo). Python 3.8+"""

from typing import Any, Dict, List

from core import sql
from core.db import get_conn


def _dicionarios(cur):
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, linha)) for linha in cur.fetchall()]


def listar_ativas(frequencia):
    # type: (str) -> List[Dict[str, Any]]
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql.consulta("serie_ativas"), (frequencia,))
            return _dicionarios(cur)


def salvar_valores(serie_id, valores):
    """Upsert idempotente. Devolve quantas linhas foram inseridas ou revisadas."""
    comando = sql.consulta("serie_valor_salvar")
    gravados = 0
    with get_conn() as conn:
        with conn.cursor() as cur:
            for data, valor in valores:
                cur.execute(comando, (serie_id, data, valor))
                gravados += max(cur.rowcount, 0)
        conn.commit()
    return gravados


def listar_resumos():
    # type: () -> List[Dict[str, Any]]
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql.consulta("serie_resumo"))
            return _dicionarios(cur)
