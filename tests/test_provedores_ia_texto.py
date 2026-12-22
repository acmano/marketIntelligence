import json

import pytest
import responses

import core.provedores_ia as pia

GROQ = "https://api.groq.com/openai/v1/chat/completions"
OPENROUTER = "https://openrouter.ai/api/v1/chat/completions"


def _resp(conteudo):
    return {"choices": [{"message": {"content": conteudo}}]}


def _corpo(chamada):
    return json.loads(chamada.request.body)


def _env(monkeypatch, provedores, **chaves):
    monkeypatch.setenv("MI_IA_PROVEDORES", provedores)
    for k, v in chaves.items():
        monkeypatch.setenv(k, v)


@responses.activate
def test_texto_devolve_texto_livre_sem_response_format(monkeypatch):
    _env(monkeypatch, "groq", GROQ_API_KEY="gk")
    responses.add(responses.POST, GROQ, json=_resp("  Resposta **livre**, não é JSON.  "))
    texto, modelo = pia.chamar_cadeia_texto("SYS", "pergunta")
    assert texto == "Resposta **livre**, não é JSON."
    assert modelo == "groq:openai/gpt-oss-120b"
    corpo = _corpo(responses.calls[0])
    assert "response_format" not in corpo
    assert corpo["reasoning_effort"] == "low"
    assert corpo["max_completion_tokens"] == 2048
    assert corpo["messages"] == [{"role": "system", "content": "SYS"},
                                 {"role": "user", "content": "pergunta"}]


@responses.activate
def test_texto_aceita_historico_de_mensagens(monkeypatch):
    _env(monkeypatch, "groq", GROQ_API_KEY="gk")
    responses.add(responses.POST, GROQ, json=_resp("ok"))
    hist = [{"role": "user", "content": "a"}, {"role": "assistant", "content": "b"},
            {"role": "user", "content": "c"}]
    pia.chamar_cadeia_texto("S", hist)
    msgs = _corpo(responses.calls[0])["messages"]
    assert [m["role"] for m in msgs] == ["system", "user", "assistant", "user"]


@responses.activate
def test_modo_json_continua_com_response_format(monkeypatch):
    _env(monkeypatch, "groq", GROQ_API_KEY="gk")
    responses.add(responses.POST, GROQ, json=_resp('{"a": 1}'))
    dados, _ = pia.chamar_cadeia("S", "U")
    assert dados == {"a": 1}
    assert _corpo(responses.calls[0])["response_format"] == {"type": "json_object"}


@responses.activate
def test_texto_cai_no_openrouter_se_groq_falha(monkeypatch):
    _env(monkeypatch, "groq,openrouter", GROQ_API_KEY="gk", OPENROUTER_API_KEY="ok")
    responses.add(responses.POST, GROQ, status=500, body="erro")
    responses.add(responses.POST, OPENROUTER, json=_resp("via openrouter"))
    texto, modelo = pia.chamar_cadeia_texto("S", "U")
    assert texto == "via openrouter"
    assert modelo == "openrouter:openai/gpt-oss-120b"
    assert _corpo(responses.calls[1])["reasoning"] == {"effort": "low"}


@responses.activate
def test_texto_conteudo_vazio_passa_ao_proximo(monkeypatch):
    _env(monkeypatch, "groq,openrouter", GROQ_API_KEY="gk", OPENROUTER_API_KEY="ok")
    responses.add(responses.POST, GROQ, json=_resp("   "))
    responses.add(responses.POST, OPENROUTER, json=_resp("certo"))
    assert pia.chamar_cadeia_texto("S", "U")[0] == "certo"


@responses.activate
def test_texto_todos_429_levanta_cota_esgotada(monkeypatch):
    _env(monkeypatch, "groq,openrouter", GROQ_API_KEY="gk", OPENROUTER_API_KEY="ok")
    responses.add(responses.POST, GROQ, status=429, body="limite")
    responses.add(responses.POST, OPENROUTER, status=429, body="limite")
    with pytest.raises(pia.CotaEsgotada):
        pia.chamar_cadeia_texto("S", "U")


def test_texto_sem_provedor_configurado_levanta_erro():
    with pytest.raises(pia.ErroProvedor):
        pia.chamar_cadeia_texto("S", "U")


def test_texto_respeita_intervalo_minimo(monkeypatch):
    _env(monkeypatch, "groq", GROQ_API_KEY="gk", MI_IA_INTERVALO_MIN_MS="2500")
    esperas = []
    monkeypatch.setattr(pia.time, "sleep", esperas.append)
    monkeypatch.setattr(pia.time, "monotonic", lambda: 100.0)
    monkeypatch.setattr(pia, "_ultima_chamada", 99.0)
    with responses.RequestsMock() as r:
        r.add(responses.POST, GROQ, json=_resp("ok"))
        pia.chamar_cadeia_texto("S", "U")
    assert esperas and abs(esperas[0] - 1.5) < 1e-6


class _Cli:
    def __init__(self):
        self.chamadas = []
        self.messages = self

    def create(self, **kw):
        self.chamadas.append(kw)
        return type("M", (), {"content": [type("B", (), {"text": " texto claude "})()]})()


def test_anthropic_so_se_listado_e_em_modo_texto(monkeypatch):
    _env(monkeypatch, "anthropic", ANTHROPIC_API_KEY="k")
    cli = _Cli()
    monkeypatch.setattr(pia, "_get_client_anthropic", lambda: cli)
    texto, modelo = pia.chamar_cadeia_texto("S", "U")
    assert texto == "texto claude"
    assert modelo.startswith("anthropic:")


def test_padrao_nunca_usa_anthropic_no_texto(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    assert "anthropic" not in pia.ler_nomes({})
    with pytest.raises(pia.ErroProvedor):
        pia.chamar_cadeia_texto("S", "U")
