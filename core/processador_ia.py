"""
Pipeline de processamento de artigos por IA.
Enriquece cada artigo com: categoria, score de relevância, tom,
entidades (países, commodities, empresas) e resumo em português.

Implementação da MKI-6.
Compatível com Python 3.8+
"""

import os
import time
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv
from loguru import logger

from core.provedores_ia import CotaEsgotada, chamar_cadeia

load_dotenv()

LIMITE_TEXTO_PADRAO = 6000
ESPERA_MAX_S = 90  # acima disso não é limite por minuto: é a cota do dia
TENTATIVAS_LIMITE_MINUTO = 5


def _limite_texto() -> int:
    try:
        return int(os.getenv("MI_TEXTO_MAX_CHARS_IA", LIMITE_TEXTO_PADRAO))
    except ValueError:
        return LIMITE_TEXTO_PADRAO


CAMPOS_OBRIGATORIOS = ["categoria", "relevancia_score", "tom", "resumo_pt", "entidades"]


PROMPT_SISTEMA = """Você é um analista de inteligência de mercado especializado na indústria de manufatura, 
com foco em matérias-primas plásticas (polipropileno, nylon, ABS e derivados) e mercados globais de 
aquecimento de água e distribuição (chuveiros elétricos, aquecedores a gás, filtros de água).

Sua tarefa é analisar artigos de notícias e retornar um JSON estruturado com as seguintes informações.
Responda APENAS com o JSON, sem texto adicional, sem blocos de código markdown."""

PROMPT_ANALISE = """Analise o artigo abaixo e retorne um JSON com exatamente esta estrutura:

{{
  "categoria": "<uma de: materia-prima | mercado-exportacao | geopolitica | economia | regulatorio | outro>",
  "relevancia_score": <inteiro de 0 a 10, onde 10 = máxima relevância para Lorenzetti S.A.>,
  "tom": "<uma de: neutro | positivo | negativo | alerta>",
  "resumo_pt": "<resumo em português com no máximo 150 palavras, focado nos impactos para a Lorenzetti>",
  "entidades": {{
    "paises": ["<lista de países mencionados>"],
    "commodities": ["<lista de matérias-primas, resinas, produtos mencionados>"],
    "empresas": ["<lista de empresas mencionadas>"]
  }}
}}

Critérios de relevância (0-10):
- 8-10: Impacto direto em PP, nylon, ABS ou mercados de exportação da Lorenzetti
- 5-7: Impacto indireto (macroeconomia, geopolítica de países produtores/consumidores)
- 2-4: Relacionado ao setor mas sem impacto claro
- 0-1: Irrelevante

Artigo:
Título: {titulo}
Fonte: {fonte}
Data: {data}

{texto}"""


def _validar(resultado: Dict[str, Any]) -> None:
    for campo in CAMPOS_OBRIGATORIOS:
        if campo not in resultado:
            raise ValueError(f"Campo '{campo}' ausente na resposta da IA")


def _chamar_ia(titulo: str, fonte: str, data: str, texto: str):
    """Classifica via cadeia de provedores. Retorna (json, 'provedor:modelo')."""
    prompt = PROMPT_ANALISE.format(
        titulo=titulo,
        fonte=fonte,
        data=data,
        texto=texto[:_limite_texto()],  # limita para economizar tokens
    )
    return chamar_cadeia(PROMPT_SISTEMA, prompt, validar=_validar)


def processar_artigo(artigo: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """
    Processa um único artigo e retorna o resultado enriquecido.
    Retorna None se o processamento falhar. Propaga CotaEsgotada (todos os
    provedores devolveram 429), para o lote parar.
    """
    artigo_id = artigo["id"]
    titulo = artigo["titulo"]
    fonte_nome = artigo.get("fonte_nome", "Desconhecida")
    data = str(artigo.get("data_publicacao", ""))
    texto_completo = artigo.get("texto_completo")
    texto = texto_completo or artigo.get("texto_bruto") or titulo  # completo > bruto > título

    try:
        resultado, modelo_ia = _chamar_ia(titulo, fonte_nome, data, texto)
        _validar(resultado)
        resultado["artigo_id"] = artigo_id
        resultado["modelo_ia"] = modelo_ia
        resultado["com_texto"] = bool(texto_completo)
        return resultado

    except CotaEsgotada:
        raise  # o lote decide parar
    except Exception as e:
        logger.error(f"Erro ao processar artigo {artigo_id} '{titulo[:50]}': {e}")
        return None


def _processar_esperando(artigo: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Processa o artigo; no limite por minuto espera o tempo pedido pelo provedor e repete.
    Propaga CotaEsgotada quando a espera é longa, desconhecida ou se repete demais."""
    for tentativa in range(1, TENTATIVAS_LIMITE_MINUTO + 1):
        try:
            return processar_artigo(artigo)
        except CotaEsgotada as e:
            if e.espera_s is None or e.espera_s > ESPERA_MAX_S or tentativa == TENTATIVAS_LIMITE_MINUTO:
                raise
            logger.info(f"Limite por minuto da IA: aguardando {e.espera_s:.0f} s para repetir.")
            time.sleep(e.espera_s + 1)
    return None


def processar_lote(artigos: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Processa uma lista de artigos e retorna os resultados com sucesso.
    """
    resultados = []
    total = len(artigos)

    for i, artigo in enumerate(artigos, 1):
        logger.info(f"Processando {i}/{total}: {artigo['titulo'][:60]}...")
        try:
            resultado = _processar_esperando(artigo)
        except CotaEsgotada as e:
            pendentes = total - i + 1
            logger.warning(
                f"Cota de IA esgotada (429 em todos os provedores): lote interrompido; "
                f"{pendentes} artigo(s) ficam para a próxima execução. {e}"
            )
            break
        if resultado:
            resultados.append(resultado)

    logger.info(f"Lote concluído: {len(resultados)}/{total} processados com sucesso.")
    return resultados
