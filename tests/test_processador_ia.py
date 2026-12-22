import json

import pytest
import responses

import core.processador_ia as proc
import core.provedores_ia as pia

GROQ = "https://api.groq.com/openai/v1/chat/completions"
OPENROUTER = "https://openrouter.ai/api/v1/chat/completions"
COMPLETO = {"categoria": "economia", "relevancia_score": 5, "tom": "neutro",
            "resumo_pt": "r", "entidades": {"paises": [], "commodities": [], "empresas": []}}


def _art(i):
    return {"id": i, "titulo": "Título %d" % i, "fonte_nome": "F", "data_publicacao": "2026-12-19",
            "texto_bruto": "texto"}


def _resp(d):
    return {"choices": [{"message": {"content": json.dumps(d)}}]}


@responses.activate
def test_modelo_ia_e_provedor_e_modelo_de_quem_respondeu(monkeypatch):
    monkeypatch.setenv("MI_IA_PROVEDORES", "groq,openrouter")
    monkeypatch.setenv("GROQ_API_KEY", "g")
    monkeypatch.setenv("OPENROUTER_API_KEY", "o")
    responses.add(responses.POST, GROQ, status=429)
    responses.add(responses.POST, OPENROUTER, json=_resp(COMPLETO))
    r = proc.processar_artigo(_art(1))
    assert r["modelo_ia"] == "openrouter:openai/gpt-oss-120b"
    assert r["artigo_id"] == 1


@responses.activate
def test_prompts_atuais_sao_enviados(monkeypatch):
    monkeypatch.setenv("MI_IA_PROVEDORES", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "g")
    responses.add(responses.POST, GROQ, json=_resp(COMPLETO))
    proc.processar_artigo(_art(1))
    msgs = json.loads(responses.calls[0].request.body)["messages"]
    assert msgs[0]["content"] == proc.PROMPT_SISTEMA
    assert "Título: Título 1" in msgs[1]["content"]


@responses.activate
def test_campo_obrigatorio_ausente_em_todos_da_none(monkeypatch):
    monkeypatch.setenv("MI_IA_PROVEDORES", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "g")
    responses.add(responses.POST, GROQ, json=_resp({"categoria": "x"}))
    assert proc.processar_artigo(_art(1)) is None


@responses.activate
def test_lote_para_quando_todos_dao_429(monkeypatch):
    monkeypatch.setenv("MI_IA_PROVEDORES", "groq,openrouter")
    monkeypatch.setenv("GROQ_API_KEY", "g")
    monkeypatch.setenv("OPENROUTER_API_KEY", "o")
    # artigos 1 e 2 ok no groq; a partir do 3 a cota acaba em ambos
    responses.add(responses.POST, GROQ, json=_resp(COMPLETO))
    responses.add(responses.POST, GROQ, json=_resp(COMPLETO))
    responses.add(responses.POST, GROQ, status=429)
    responses.add(responses.POST, OPENROUTER, status=429)
    artigos = [_art(i) for i in range(1, 6)]
    resultados = proc.processar_lote(artigos)
    assert [r["artigo_id"] for r in resultados] == [1, 2]
    # 2 chamadas ok + (groq 429 + openrouter 429) do artigo 3; artigos 4 e 5 nem tentados
    assert len(responses.calls) == 4


def test_lote_registra_quantos_ficaram(monkeypatch):
    msgs = []
    monkeypatch.setattr(proc.logger, "warning", lambda m: msgs.append(m))

    def falso(artigo):
        if artigo["id"] == 2:
            raise pia.CotaEsgotada("cota")
        return {"artigo_id": artigo["id"]}

    monkeypatch.setattr(proc, "processar_artigo", falso)
    r = proc.processar_lote([_art(1), _art(2), _art(3), _art(4)])
    assert [x["artigo_id"] for x in r] == [1]
    assert "3 artigo(s) ficam para a próxima execução" in msgs[0]


def test_lote_continua_quando_falha_nao_e_cota(monkeypatch):
    monkeypatch.setattr(proc, "processar_artigo",
                        lambda a: None if a["id"] == 1 else {"artigo_id": a["id"]})
    assert [x["artigo_id"] for x in proc.processar_lote([_art(1), _art(2)])] == [2]


@responses.activate
def test_usa_o_texto_completo_e_marca_com_texto(monkeypatch):
    monkeypatch.setenv("MI_IA_PROVEDORES", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "g")
    responses.add(responses.POST, GROQ, json=_resp(COMPLETO))
    art = _art(1)
    art["texto_completo"] = "CORPO COMPLETO DA MATERIA " + "x" * 8000
    r = proc.processar_artigo(art)
    assert r["com_texto"] is True
    enviado = json.loads(responses.calls[0].request.body)["messages"][-1]["content"]
    assert "CORPO COMPLETO DA MATERIA" in enviado and "texto\n" not in enviado.split("Artigo:")[1][-30:]
    assert len(enviado) < 6000 + 1500  # limitado por MI_TEXTO_MAX_CHARS_IA (6000)


@responses.activate
def test_sem_texto_completo_com_texto_e_falso(monkeypatch):
    monkeypatch.setenv("MI_IA_PROVEDORES", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "g")
    responses.add(responses.POST, GROQ, json=_resp(COMPLETO))
    assert proc.processar_artigo(_art(1))["com_texto"] is False


def test_limite_de_texto_da_ia_vem_do_ambiente(monkeypatch):
    monkeypatch.setenv("MI_TEXTO_MAX_CHARS_IA", "1234")
    assert proc._limite_texto() == 1234
    monkeypatch.setenv("MI_TEXTO_MAX_CHARS_IA", "x")
    assert proc._limite_texto() == proc.LIMITE_TEXTO_PADRAO


def _lote_com_cota(monkeypatch, espera_s, falhas):
    """Processa dois artigos; o primeiro estoura a cota `falhas` vezes. Devolve (ids, esperas)."""
    esperas, restantes = [], [falhas]

    def falso(artigo):
        if artigo["id"] == 1 and restantes[0] > 0:
            restantes[0] -= 1
            raise pia.CotaEsgotada("429", espera_s)
        return {"artigo_id": artigo["id"]}

    monkeypatch.setattr(proc, "processar_artigo", falso)
    monkeypatch.setattr(proc.time, "sleep", esperas.append)
    return [x["artigo_id"] for x in proc.processar_lote([_art(1), _art(2)])], esperas


def test_limite_por_minuto_espera_e_continua_o_lote(monkeypatch):
    assert _lote_com_cota(monkeypatch, 9, 2) == ([1, 2], [10, 10])


@pytest.mark.parametrize("espera_s", [None, 4000])
def test_cota_do_dia_interrompe_sem_esperar(monkeypatch, espera_s):
    assert _lote_com_cota(monkeypatch, espera_s, 1) == ([], [])


def test_limite_por_minuto_repetido_demais_interrompe(monkeypatch):
    ids, esperas = _lote_com_cota(monkeypatch, 9, 99)
    assert ids == [] and len(esperas) == proc.TENTATIVAS_LIMITE_MINUTO - 1
