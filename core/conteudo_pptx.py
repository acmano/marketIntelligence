"""
Textos das seções do PowerPoint semanal, gerados pela cadeia de IA gratuita
(core/provedores_ia.chamar_cadeia_texto). Compatível com Python 3.8+
"""

from typing import Any, Dict, List, Optional

from core.provedores_ia import chamar_cadeia_texto

SISTEMA = ("Você é analista de inteligência de mercado da Lorenzetti S.A. "
           "Responda sempre em português do Brasil, de forma objetiva, sem rodeios.")

TEXTO_INICIO_MAX = 700
SEM_ARTIGOS = "Nenhum artigo relevante encontrado nesta categoria para a semana."


def montar_prompts(contexto: str) -> Dict[str, str]:
    return {
        "resumo":     f"Escreva um sumario executivo em portugues (max 150 palavras) dos artigos mais importantes para a Lorenzetti S.A.:\n{contexto}",
        "materias":   f"Analise em portugues (max 200 palavras) os impactos nos precos e disponibilidade de PP, ABS e Nylon:\n{contexto}",
        "exportacao": f"Analise em portugues (max 200 palavras) as tendencias nos mercados de exportacao da Lorenzetti:\n{contexto}",
        "geopolitica": f"Analise em portugues (max 150 palavras) os impactos geopoliticos para a Lorenzetti:\n{contexto}",
        "alertas":    f"Liste 3 a 5 alertas em portugues no formato 'ALERTA: [risco] | Acao: [acao]':\n{contexto}",
        "preditivo":  f"Analise preditiva em portugues para as proximas 2-4 semanas para a Lorenzetti:\n{contexto}",
    }


def _bloco_artigo(a: Dict[str, Any]) -> str:
    """Titulo, fonte e resumo (feito do texto completo) + o inicio do texto, quando existe."""
    bloco = f"Titulo: {a['titulo']}\nFonte: {a['fonte_nome']}\nResumo: {a.get('resumo_pt', '')}"
    inicio = " ".join((a.get("texto_inicio") or "").split())
    if inicio:
        bloco += f"\nTrecho da materia: {inicio[:TEXTO_INICIO_MAX]}"
    return bloco


def gerar_conteudo(artigos: List[Dict[str, Any]], tipo: str, env: Optional[Any] = None) -> str:
    if not artigos:
        return SEM_ARTIGOS
    contexto = "\n---\n".join([_bloco_artigo(a) for a in artigos])
    texto, _ = chamar_cadeia_texto(SISTEMA, montar_prompts(contexto)[tipo], env=env)
    return texto
