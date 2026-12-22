"""
Junta o resultado da busca por artigo (mi.buscar_similares) com os trechos de texto mais
parecidos com a pergunta, para o chat citar o PARAGRAFO e nao so o titulo.

 * artigos ja encontrados ganham ate `por_artigo` trechos (campo "trechos");
 * trechos de artigos que a busca por resumo nao trouxe viram artigos extras (ate `extras`),
   porque o texto completo pode responder o que o resumo nao diz.
Sem banco aqui: `buscar` e injetavel (padrao core.trechos_repo.buscar_trechos).
Compativel com Python 3.8+
"""

from typing import Any, Callable, Dict, List, Optional

from loguru import logger

CAMPOS_ARTIGO = ["artigo_id", "titulo", "url", "resumo_pt", "categoria", "relevancia", "tom",
                 "fonte_nome", "data_publicacao", "similaridade"]


def enriquecer_com_trechos(artigos, vetor, top_k=8, categoria=None, dias=90, por_artigo=2,
                           extras=3, buscar=None):
    # type: (List[Dict[str, Any]], List[float], int, Optional[str], int, int, int, Optional[Callable]) -> List[Dict[str, Any]]
    if buscar is None:
        from core.trechos_repo import buscar_trechos as buscar
    achados = buscar(vetor, limite=max(top_k, 4) * 3, categoria=categoria, dias=dias)
    por_id = {str(a["artigo_id"]): a for a in artigos}
    for a in artigos:
        a.setdefault("trechos", [])
    novos = []  # type: List[Dict[str, Any]]
    for t in achados:
        chave = str(t["artigo_id"])
        item = por_id.get(chave)
        if item is None:
            if len(novos) >= extras:
                continue
            item = {c: t.get(c) for c in CAMPOS_ARTIGO}
            item["similaridade"] = t["similaridade"]
            item["trechos"] = []
            por_id[chave] = item
            novos.append(item)
        if len(item["trechos"]) < por_artigo:
            item["trechos"].append({"ordem": t["trecho_ordem"], "texto": t["trecho"],
                                    "similaridade": t["similaridade"]})
    return artigos + novos


def enriquecer_sem_falhar(artigos, vetor, **kwargs):
    # type: (List[Dict[str, Any]], List[float], ...) -> List[Dict[str, Any]]
    """Como enriquecer_com_trechos, mas se a busca nos trechos falhar (ex.: migracao 005 ainda nao
    aplicada) o chat segue so com titulo e resumo."""
    try:
        return enriquecer_com_trechos(artigos, vetor, **kwargs)
    except Exception as e:
        logger.warning("Busca de trechos indisponivel, usando so os resumos: %s", e)
        return artigos
