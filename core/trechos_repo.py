"""
Repositorio dos trechos do texto completo (mi.artigos_trechos): fila de artigos a dividir,
gravacao dos trechos com vetor e a busca dos trechos mais parecidos com a pergunta do chat.
SQL em core/queries. Compativel com Python 3.8+
"""

from typing import Any, Dict, List, Optional, Sequence

from core import sql
from core.db import get_conn


def _linhas(cur):
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def buscar_artigos_sem_trechos(score_min=4, limite=100):
    # type: (int, int) -> List[Dict[str, Any]]
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql.consulta("trechos_pendentes"), (score_min, limite))
            return _linhas(cur)


def salvar_trechos(artigo_id, trechos, vetores, modelo):
    # type: (Any, Sequence[str], Sequence[List[float]], str) -> int
    """Substitui os trechos do artigo (apaga e insere, numa transacao so)."""
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql.arquivo("trechos_apagar"), (str(artigo_id),))
            for ordem, (txt, vet) in enumerate(zip(trechos, vetores)):
                cur.execute(sql.arquivo("trechos_inserir"),
                            (str(artigo_id), ordem, txt, str(vet), modelo))
        conn.commit()
    return len(trechos)


def buscar_trechos(vetor, limite=24, categoria=None, dias=90, score_min=4):
    # type: (List[float], int, Optional[str], int, int) -> List[Dict[str, Any]]
    """Os `limite` trechos mais proximos do vetor da pergunta (mais parecido primeiro)."""
    params = {"vetor": str(vetor), "limite": limite, "categoria": categoria,
              "dias": dias, "score_min": score_min}
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql.consulta("trechos_buscar"), params)
            return _linhas(cur)
