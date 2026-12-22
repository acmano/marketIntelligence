"""
Pipeline de geração de embeddings em lote.
Processa artigos com score >= MI_SCORE_MIN_EMBEDDING que ainda não têm vetor e gera os
vetores com o modelo LOCAL e gratuito multilingual-e5-small (embeddings/generator.py).

Depois da migração 004 (vetores de 384 dimensões, tabela esvaziada), todos os artigos
voltam a ficar "sem vetor": a mesma tarefa os reprocessa em lotes até acabar ou atingir
o limite da execução (MI_EMBEDDING_LIMITE_EXEC; 0 = sem limite).
Compatível com Python 3.8+
"""

import os
from typing import Optional

from dotenv import load_dotenv
from loguru import logger

load_dotenv()

LOTE_PADRAO = 100
LIMITE_EXEC_PADRAO = 300


def _inteiro_env(nome: str, padrao: int) -> int:
    try:
        return int(os.getenv(nome, padrao))
    except (TypeError, ValueError):
        return padrao


def gerar_embeddings_pendentes(score_min: Optional[int] = None, limite: Optional[int] = None,
                               tamanho_lote: Optional[int] = None) -> int:
    """
    Gera embeddings para os artigos processados que ainda não têm vetor, em lotes.
    `limite` = máximo de artigos na execução (None lê MI_EMBEDDING_LIMITE_EXEC, padrão 300;
    0 = todos). Retorna a quantidade de embeddings gerados com sucesso.
    """
    from embeddings.generator import NOME_MODELO, gerar_embeddings, texto_artigo
    from core.embeddings_repo import buscar_artigos_nao_vetorizados, salvar_embedding

    score_min = score_min or _inteiro_env("MI_SCORE_MIN_EMBEDDING", 4)
    if limite is None:
        limite = _inteiro_env("MI_EMBEDDING_LIMITE_EXEC", LIMITE_EXEC_PADRAO)
    tamanho_lote = tamanho_lote or _inteiro_env("MI_EMBEDDING_LOTE", LOTE_PADRAO)

    gerados = 0
    tentados = 0
    while limite <= 0 or tentados < limite:
        pedido = tamanho_lote if limite <= 0 else min(tamanho_lote, limite - tentados)
        artigos = buscar_artigos_nao_vetorizados(score_min=score_min, limite=pedido)
        if not artigos:
            if tentados == 0:
                logger.info("Nenhum artigo pendente de embedding.")
            break
        tentados += len(artigos)
        gerados_lote = _processar_lote(artigos, gerar_embeddings, texto_artigo,
                                       salvar_embedding, NOME_MODELO)
        gerados += gerados_lote
        logger.info(f"  {gerados}/{tentados} embeddings gerados (modelo {NOME_MODELO})...")
        if gerados_lote == 0:  # nada salvo: evita laço infinito sobre os mesmos artigos
            break

    logger.info(f"Concluído: {gerados}/{tentados} embeddings gerados.")
    return gerados


def _processar_lote(artigos, gerar_embeddings, texto_artigo, salvar_embedding, modelo) -> int:
    textos, validos = [], []
    for artigo in artigos:
        try:
            textos.append(texto_artigo(artigo["titulo"], artigo.get("resumo_pt") or artigo["titulo"]))
            validos.append(artigo)
        except Exception as e:
            logger.error(f"Artigo {artigo.get('id')} sem texto: {e}")
    if not validos:
        return 0
    try:
        vetores = gerar_embeddings(textos, "passage")
    except Exception as e:
        logger.error(f"Erro ao gerar o lote de embeddings: {e}")
        return 0
    gerados = 0
    for artigo, vetor in zip(validos, vetores):
        if salvar_embedding(str(artigo["id"]), vetor, modelo, bool(artigo.get("com_texto"))):
            gerados += 1
    return gerados
