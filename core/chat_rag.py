"""
Resposta do chat do agente (RAG): monta o contexto dos artigos e chama a cadeia
de IA gratuita em modo texto (core/provedores_ia.chamar_cadeia_texto).

Sem Streamlit aqui, para poder ser testado. Compatível com Python 3.8+
"""

from typing import Any, Dict, List, Optional, Tuple

from core.provedores_ia import chamar_cadeia_texto

HISTORICO_MAX = 6


def montar_contexto(artigos: List[Dict[str, Any]]) -> str:
    partes = []
    for i, a in enumerate(artigos, 1):
        data = a["data_publicacao"].strftime("%d/%m/%Y") if a["data_publicacao"] else "s/d"
        partes.append(
            f"[Artigo {i}]\n"
            f"Fonte: {a['fonte_nome']} | Data: {data} | Categoria: {a['categoria']}\n"
            f"Titulo: {a['titulo']}\n"
            f"Resumo: {a['resumo_pt'] or 'Sem resumo disponivel'}\n"
        )
    return "\n---\n".join(partes)


def montar_mensagens(pergunta: str, artigos: List[Dict[str, Any]],
                     historico: List[Dict[str, str]]) -> List[Dict[str, str]]:
    """Últimas mensagens do histórico + a pergunta com o contexto dos artigos."""
    mensagens = [{"role": m["role"], "content": m["content"]} for m in historico[-HISTORICO_MAX:]]
    mensagens.append({
        "role": "user",
        "content": f"Contexto:\n{montar_contexto(artigos)}\n\n---\nPergunta: {pergunta}",
    })
    return mensagens


def gerar_resposta(pergunta: str, artigos: List[Dict[str, Any]], historico: List[Dict[str, str]],
                   sistema: str, env: Optional[Any] = None) -> Tuple[str, str]:
    """Devolve (resposta, "provedor:modelo")."""
    return chamar_cadeia_texto(sistema, montar_mensagens(pergunta, artigos, historico), env=env)
