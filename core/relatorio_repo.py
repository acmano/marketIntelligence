"""
Artigos da semana para o PowerPoint, com o inicio do texto completo (quando existe) alem do
resumo. SQL em core/queries/relatorio_artigos-*.sql. Compativel com Python 3.8+
"""

from typing import Any, Dict, List

from core import sql
from core.db import get_conn

MAX_CHARS_TEXTO = 700


def buscar_artigos_semana(categoria, inicio, fim, score_min=5, limite=5,
                          max_chars_texto=MAX_CHARS_TEXTO):
    # type: (str, Any, Any, int, int, int) -> List[Dict[str, Any]]
    params = {"categoria": categoria, "inicio": inicio, "fim": fim, "score_min": score_min,
              "limite": limite, "max_chars_texto": max_chars_texto}
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql.consulta("relatorio_artigos"), params)
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, r)) for r in cur.fetchall()]
