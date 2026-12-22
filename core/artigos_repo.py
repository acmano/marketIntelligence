"""
Repositório de artigos.
Toda persistência passa por aqui — os scrapers não conhecem SQL.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional
from uuid import UUID

from loguru import logger

from . import sql
from .db import get_conn


@dataclass
class ArtigoNovo:
    """DTO de entrada: dados brutos coletados pelo scraper."""
    fonte_id: UUID
    titulo: str
    url: str
    texto_bruto: Optional[str] = None
    data_publicacao: Optional[datetime] = None


def salvar_artigos(artigos: list[ArtigoNovo]) -> int:
    """
    Persiste lista de artigos ignorando duplicatas: mesma url, ou a materia que ja veio pelo
    link do Google Noticias (mesma fonte; url real ou titulo iguais) quando o feed passa a ser direto.
    Retorna quantidade de artigos efetivamente inseridos.
    """
    if not artigos:
        return 0

    novos = 0
    with get_conn() as conn:
        with conn.cursor() as cur:
            for a in artigos:
                cur.execute(sql.consulta("artigos_inserir"), {
                    "fonte_id": str(a.fonte_id), "titulo": a.titulo, "url": a.url,
                    "texto_bruto": a.texto_bruto, "data_publicacao": a.data_publicacao,
                })
                if cur.rowcount > 0:
                    novos += 1
        conn.commit()

    return novos


def buscar_nao_processados(limite: int = 100) -> list[dict]:
    """Artigos ainda nao processados pela IA, por data de coleta. Traz `texto_completo`
    (mi.artigos_texto, status ok) quando ja foi baixado."""
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql.consulta("artigos_nao_processados"), (limite,))
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, row)) for row in cur.fetchall()]


def marcar_processado(artigo_id: UUID) -> None:
    """Marca um artigo como processado após enriquecimento pela IA."""
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE mi.artigos SET processado = TRUE WHERE id = %s",
                (str(artigo_id),),
            )
        conn.commit()
