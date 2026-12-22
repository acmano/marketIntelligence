"""
Repositório de embeddings.
Persiste e consulta vetores em mi.embeddings via pgvector.
Compatível com Python 3.8+
"""

from typing import Any, Dict, List, Optional
from uuid import UUID

from loguru import logger

from . import sql
from .db import get_conn


def salvar_embedding(artigo_id: str, embedding: List[float], modelo: str,
                     com_texto: bool = False) -> bool:
    """
    Persiste o embedding de um artigo em mi.embeddings (atualiza se ja existir).
    `com_texto` = o resumo que gerou o vetor veio do texto completo da materia.
    """
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(sql.consulta("embedding_salvar"),
                            (str(artigo_id), str(embedding), modelo, bool(com_texto)))
            conn.commit()
        return True
    except Exception as e:
        logger.error(f"Erro ao salvar embedding para artigo {artigo_id}: {e}")
        return False


def buscar_artigos_nao_vetorizados(score_min: int = 4, limite: int = 200) -> List[Dict[str, Any]]:
    """
    Artigos processados com score >= score_min sem embedding, ou cujo embedding e anterior ao
    resumo feito com o texto completo (p.com_texto e NOT e.com_texto): esses sao regerados.
    """
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql.consulta("embedding_pendentes"), (score_min, limite))
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, row)) for row in cur.fetchall()]
