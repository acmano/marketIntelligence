"""
Resposta do chat do agente (RAG): monta o contexto dos artigos e chama a cadeia
de IA gratuita em modo texto (core/provedores_ia.chamar_cadeia_texto).

Sem Streamlit aqui, para poder ser testado. Compatível com Python 3.8+
"""

from typing import Any, Dict, List, Optional, Tuple

from core.provedores_ia import chamar_cadeia_texto
from core.series_contexto import INSTRUCAO_SERIES

HISTORICO_MAX = 6
TRECHO_MAX_CHARS = 900

INSTRUCAO_CITACAO = (
    "Os artigos trazem TRECHOS do texto completo da materia. Use-os como evidencia: cite entre "
    "aspas curtas o trecho que sustenta cada afirmacao importante, indicando [Artigo N] e a fonte. "
    "Se so houver titulo/resumo, diga isso. Nao invente dados que nao estejam nos trechos."
)


def _formatar_trechos(trechos: List[Dict[str, Any]]) -> str:
    linhas = []
    for j, t in enumerate(trechos, 1):
        texto = " ".join((t.get("texto") or "").split())[:TRECHO_MAX_CHARS]
        linhas.append(f'Trecho {j}: "{texto}"')
    return "\n".join(linhas) + "\n"


def montar_contexto(artigos: List[Dict[str, Any]]) -> str:
    partes = []
    for i, a in enumerate(artigos, 1):
        data = a["data_publicacao"].strftime("%d/%m/%Y") if a["data_publicacao"] else "s/d"
        bloco = (
            f"[Artigo {i}]\n"
            f"Fonte: {a['fonte_nome']} | Data: {data} | Categoria: {a['categoria']}\n"
            f"Titulo: {a['titulo']}\n"
            f"Resumo: {a['resumo_pt'] or 'Sem resumo disponivel'}\n"
        )
        if a.get("trechos"):
            bloco += _formatar_trechos(a["trechos"])
        partes.append(bloco)
    return "\n---\n".join(partes)


def montar_mensagens(pergunta: str, artigos: List[Dict[str, Any]],
                     historico: List[Dict[str, str]], series: str = "") -> List[Dict[str, str]]:
    """Últimas mensagens do histórico + a pergunta com o contexto dos artigos."""
    mensagens = [{"role": m["role"], "content": m["content"]} for m in historico[-HISTORICO_MAX:]]
    contexto = montar_contexto(artigos)
    if series:
        contexto = series + "\n\n---\n" + contexto
    mensagens.append({"role": "user", "content": f"Contexto:\n{contexto}\n\n---\nPergunta: {pergunta}"})
    return mensagens


def gerar_resposta(pergunta: str, artigos: List[Dict[str, Any]], historico: List[Dict[str, str]],
                   sistema: str, env: Optional[Any] = None, series: str = "") -> Tuple[str, str]:
    """Devolve (resposta, "provedor:modelo")."""
    if any(a.get("trechos") for a in artigos):
        sistema = sistema + "\n" + INSTRUCAO_CITACAO
    if series:
        sistema = sistema + "\n" + INSTRUCAO_SERIES
    return chamar_cadeia_texto(sistema, montar_mensagens(pergunta, artigos, historico, series), env=env)
