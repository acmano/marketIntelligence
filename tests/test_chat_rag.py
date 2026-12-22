import json
from datetime import datetime

import pytest
import responses

from core import chat_rag

GROQ = "https://api.groq.com/openai/v1/chat/completions"


def _artigo(i=1, data=datetime(2026, 3, 5)):
    return {"fonte_nome": "Reuters", "data_publicacao": data, "categoria": "economia",
            "titulo": "Titulo %d" % i, "resumo_pt": "Resumo %d" % i}


def test_montar_contexto_formato():
    ctx = chat_rag.montar_contexto([_artigo(1), _artigo(2, None)])
    assert "[Artigo 1]\nFonte: Reuters | Data: 05/03/2026 | Categoria: economia\nTitulo: Titulo 1\nResumo: Resumo 1\n" in ctx
    assert "Data: s/d" in ctx
    assert "\n---\n[Artigo 2]" in ctx


def test_contexto_inclui_trechos_do_texto():
    a = _artigo()
    a["trechos"] = [{"ordem": 0, "texto": "O  preco\ndo PP subiu 5%."}, {"ordem": 1, "texto": "x" * 2000}]
    ctx = chat_rag.montar_contexto([a])
    assert 'Trecho 1: "O preco do PP subiu 5%."' in ctx
    assert ctx.count("x") == chat_rag.TRECHO_MAX_CHARS


def test_sem_trechos_contexto_nao_muda():
    assert "Trecho" not in chat_rag.montar_contexto([_artigo()])


def test_resumo_ausente():
    a = _artigo()
    a["resumo_pt"] = None
    assert "Sem resumo disponivel" in chat_rag.montar_contexto([a])


def test_montar_mensagens_limita_historico_a_6_e_poe_pergunta_no_fim():
    hist = [{"role": "user" if i % 2 == 0 else "assistant", "content": "m%d" % i, "extra": 1}
            for i in range(10)]
    msgs = chat_rag.montar_mensagens("Qual o preco?", [_artigo()], hist)
    assert len(msgs) == 7
    assert msgs[0] == {"role": "user", "content": "m4"}
    assert msgs[-1]["role"] == "user"
    assert msgs[-1]["content"].startswith("Contexto:\n[Artigo 1]")
    assert msgs[-1]["content"].endswith("---\nPergunta: Qual o preco?")


@responses.activate
def test_gerar_resposta_usa_cadeia_gratuita_com_mesmo_prompt(monkeypatch):
    monkeypatch.setenv("MI_IA_PROVEDORES", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "gk")
    responses.add(responses.POST, GROQ,
                  json={"choices": [{"message": {"content": "Resposta do chat"}}]})
    texto, modelo = chat_rag.gerar_resposta("Pergunta?", [_artigo()], [], "PROMPT SISTEMA")
    assert texto == "Resposta do chat"
    assert modelo == "groq:openai/gpt-oss-120b"
    corpo = json.loads(responses.calls[0].request.body)
    assert corpo["messages"][0] == {"role": "system", "content": "PROMPT SISTEMA"}
    assert "Pergunta: Pergunta?" in corpo["messages"][-1]["content"]


@responses.activate
def test_instrucao_de_citacao_so_quando_ha_trechos(monkeypatch):
    monkeypatch.setenv("MI_IA_PROVEDORES", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "gk")
    responses.add(responses.POST, GROQ, json={"choices": [{"message": {"content": "ok"}}]})
    chat_rag.gerar_resposta("P?", [_artigo()], [], "SISTEMA")
    assert json.loads(responses.calls[0].request.body)["messages"][0]["content"] == "SISTEMA"
    a = _artigo()
    a["trechos"] = [{"ordem": 0, "texto": "texto da materia"}]
    chat_rag.gerar_resposta("P?", [a], [], "SISTEMA")
    sistema = json.loads(responses.calls[1].request.body)["messages"][0]["content"]
    assert sistema.startswith("SISTEMA") and chat_rag.INSTRUCAO_CITACAO in sistema


@responses.activate
def test_series_entram_no_contexto_com_a_instrucao(monkeypatch):
    monkeypatch.setenv("MI_IA_PROVEDORES", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "gk")
    responses.add(responses.POST, GROQ, json={"choices": [{"message": {"content": "ok"}}]})
    chat_rag.gerar_resposta("P?", [_artigo()], [], "SISTEMA", series="[Serie: Cobre]")
    msgs = json.loads(responses.calls[0].request.body)["messages"]
    assert chat_rag.INSTRUCAO_SERIES in msgs[0]["content"]
    assert msgs[-1]["content"].startswith("Contexto:\n[Serie: Cobre]\n\n---\n[Artigo 1]")
