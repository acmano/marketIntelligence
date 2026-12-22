import json

import responses

from core import conteudo_pptx

GROQ = "https://api.groq.com/openai/v1/chat/completions"
ARTIGOS = [{"titulo": "T1", "fonte_nome": "F1", "resumo_pt": "R1"},
           {"titulo": "T2", "fonte_nome": "F2"}]


def test_sem_artigos_nao_chama_ia():
    assert conteudo_pptx.gerar_conteudo([], "resumo", env={}) == conteudo_pptx.SEM_ARTIGOS


def test_prompts_cobrem_todas_as_secoes():
    assert set(conteudo_pptx.montar_prompts("X")) == {
        "resumo", "materias", "exportacao", "geopolitica", "alertas", "preditivo"}


@responses.activate
def test_gera_texto_pela_cadeia_gratuita():
    env = {"MI_IA_PROVEDORES": "groq", "GROQ_API_KEY": "gk", "MI_IA_INTERVALO_MIN_MS": "0"}
    responses.add(responses.POST, GROQ, json={"choices": [{"message": {"content": "Sumario pronto"}}]})
    assert conteudo_pptx.gerar_conteudo(ARTIGOS, "resumo", env=env) == "Sumario pronto"
    corpo = json.loads(responses.calls[0].request.body)
    assert corpo["messages"][0]["content"] == conteudo_pptx.SISTEMA
    usuario = corpo["messages"][1]["content"]
    assert "sumario executivo" in usuario
    assert "Titulo: T1\nFonte: F1\nResumo: R1" in usuario
    assert "Titulo: T2\nFonte: F2\nResumo: " in usuario
    assert "response_format" not in corpo
