import json

import pytest
import responses

import core.provedores_ia as pia

GROQ = "https://api.groq.com/openai/v1/chat/completions"
OPENROUTER = "https://openrouter.ai/api/v1/chat/completions"
OK = {"categoria": "economia", "relevancia_score": 5}


def _resp(conteudo):
    return {"choices": [{"message": {"content": conteudo}}]}


def _corpo(chamada):
    return json.loads(chamada.request.body)


def _env(monkeypatch, provedores, **chaves):
    monkeypatch.setenv("MI_IA_PROVEDORES", provedores)
    for k, v in chaves.items():
        monkeypatch.setenv(k, v)


class _MsgFalsa:
    def __init__(self, texto):
        self.content = [type("B", (), {"text": texto})()]


class _ClienteFalso:
    def __init__(self, texto):
        self.chamadas = []
        self.messages = self
        self._texto = texto

    def create(self, **kw):
        self.chamadas.append(kw)
        return _MsgFalsa(self._texto)


def test_anthropic_explicito_com_modelo_do_env(monkeypatch):
    monkeypatch.setenv("MI_IA_PROVEDORES", "anthropic")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    monkeypatch.setenv("ANTHROPIC_MODEL", "claude-x")
    cli = _ClienteFalso(json.dumps(OK))
    monkeypatch.setattr(pia, "_get_client_anthropic", lambda: cli)
    dados, modelo = pia.chamar_cadeia("SYS", "USR")
    assert dados == OK
    assert modelo == "anthropic:claude-x"
    assert cli.chamadas[0]["model"] == "claude-x"
    assert cli.chamadas[0]["system"] == "SYS"
    assert cli.chamadas[0]["messages"] == [{"role": "user", "content": "USR"}]
    assert cli.chamadas[0]["max_tokens"] == 1024


def test_anthropic_modelo_padrao(monkeypatch):
    monkeypatch.setenv("MI_IA_PROVEDORES", "anthropic")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    monkeypatch.setattr(pia, "_get_client_anthropic", lambda: _ClienteFalso(json.dumps(OK)))
    assert pia.chamar_cadeia("S", "U")[1] == "anthropic:claude-sonnet-5-5"


@responses.activate
def test_groq_formato_da_chamada_e_modelo_gravado(monkeypatch):
    _env(monkeypatch, "groq", GROQ_API_KEY="gk")
    responses.add(responses.POST, GROQ, json=_resp(json.dumps(OK)))
    dados, modelo = pia.chamar_cadeia("SYS", "USR")
    assert dados == OK
    assert modelo == "groq:openai/gpt-oss-120b"
    c = responses.calls[0]
    corpo = _corpo(c)
    assert c.request.headers["Authorization"] == "Bearer gk"
    assert corpo["messages"] == [{"role": "system", "content": "SYS"},
                                 {"role": "user", "content": "USR"}]
    assert corpo["response_format"] == {"type": "json_object"}
    assert corpo["reasoning_effort"] == "low"
    assert corpo["max_completion_tokens"] == 2048
    assert "max_tokens" not in corpo


@responses.activate
def test_openrouter_campos_proprios(monkeypatch):
    _env(monkeypatch, "openrouter", OPENROUTER_API_KEY="ok", MI_IA_MODELO="openai/gpt-oss-20b:free")
    responses.add(responses.POST, OPENROUTER, json=_resp(json.dumps(OK)))
    _, modelo = pia.chamar_cadeia("S", "U")
    corpo = _corpo(responses.calls[0])
    assert modelo == "openrouter:openai/gpt-oss-20b:free"
    assert corpo["reasoning"] == {"effort": "low"}
    assert corpo["max_tokens"] == 2048
    assert "reasoning_effort" not in corpo and "max_completion_tokens" not in corpo


@responses.activate
def test_modelo_sem_gpt_oss_nao_manda_raciocinio(monkeypatch):
    _env(monkeypatch, "groq", GROQ_API_KEY="gk", MI_IA_MODELO="qwen/qwen3-32b")
    responses.add(responses.POST, GROQ, json=_resp(json.dumps(OK)))
    pia.chamar_cadeia("S", "U")
    assert "reasoning_effort" not in _corpo(responses.calls[0])


@responses.activate
def test_cadeia_groq_429_passa_ao_openrouter(monkeypatch):
    _env(monkeypatch, "groq,openrouter", GROQ_API_KEY="gk", OPENROUTER_API_KEY="ok")
    responses.add(responses.POST, GROQ, status=429, body="limite")
    responses.add(responses.POST, OPENROUTER, json=_resp(json.dumps(OK)))
    dados, modelo = pia.chamar_cadeia("S", "U")
    assert dados == OK
    assert modelo == "openrouter:openai/gpt-oss-120b"
    assert len(responses.calls) == 2


@responses.activate
def test_5xx_e_timeout_passam_ao_proximo(monkeypatch):
    import requests
    _env(monkeypatch, "groq,openrouter", GROQ_API_KEY="gk", OPENROUTER_API_KEY="ok")
    responses.add(responses.POST, GROQ, body=requests.Timeout("lento"))
    responses.add(responses.POST, OPENROUTER, json=_resp(json.dumps(OK)))
    assert pia.chamar_cadeia("S", "U")[1].startswith("openrouter:")


@responses.activate
def test_provedor_sem_chave_e_ignorado(monkeypatch):
    _env(monkeypatch, "groq,openrouter", OPENROUTER_API_KEY="ok")
    responses.add(responses.POST, OPENROUTER, json=_resp(json.dumps(OK)))
    assert pia.chamar_cadeia("S", "U")[1].startswith("openrouter:")
    assert len(responses.calls) == 1
    assert responses.calls[0].request.url == OPENROUTER


def test_sem_nenhuma_chave_levanta_erro_nao_cota(monkeypatch):
    _env(monkeypatch, "groq,openrouter,anthropic")
    with pytest.raises(pia.ErroProvedor) as e:
        pia.chamar_cadeia("S", "U")
    assert not isinstance(e.value, pia.CotaEsgotada)


@responses.activate
def test_json_em_bloco_markdown(monkeypatch):
    _env(monkeypatch, "groq", GROQ_API_KEY="gk")
    responses.add(responses.POST, GROQ, json=_resp("```json\n" + json.dumps(OK) + "\n```"))
    assert pia.chamar_cadeia("S", "U")[0] == OK


@responses.activate
def test_json_invalido_ou_vazio_passa_ao_proximo(monkeypatch):
    _env(monkeypatch, "groq,openrouter", GROQ_API_KEY="gk", OPENROUTER_API_KEY="ok")
    responses.add(responses.POST, GROQ, json=_resp("isto não é json"))
    responses.add(responses.POST, OPENROUTER, json=_resp(json.dumps(OK)))
    assert pia.chamar_cadeia("S", "U")[1].startswith("openrouter:")


@responses.activate
def test_validacao_de_campos_falha_passa_ao_proximo(monkeypatch):
    _env(monkeypatch, "groq,openrouter", GROQ_API_KEY="gk", OPENROUTER_API_KEY="ok")
    responses.add(responses.POST, GROQ, json=_resp(json.dumps({"categoria": "x"})))
    responses.add(responses.POST, OPENROUTER, json=_resp(json.dumps(OK)))

    def validar(d):
        if "relevancia_score" not in d:
            raise ValueError("falta")

    assert pia.chamar_cadeia("S", "U", validar=validar)[1].startswith("openrouter:")


@responses.activate
def test_todos_429_levanta_cota_esgotada(monkeypatch):
    _env(monkeypatch, "groq,openrouter", GROQ_API_KEY="gk", OPENROUTER_API_KEY="ok")
    responses.add(responses.POST, GROQ, status=429)
    responses.add(responses.POST, OPENROUTER, status=429)
    with pytest.raises(pia.CotaEsgotada):
        pia.chamar_cadeia("S", "U")


@responses.activate
def test_429_misturado_com_500_nao_e_cota(monkeypatch):
    _env(monkeypatch, "groq,openrouter", GROQ_API_KEY="gk", OPENROUTER_API_KEY="ok")
    responses.add(responses.POST, GROQ, status=429)
    responses.add(responses.POST, OPENROUTER, status=500)
    with pytest.raises(pia.ErroProvedor) as e:
        pia.chamar_cadeia("S", "U")
    assert not isinstance(e.value, pia.CotaEsgotada)


@responses.activate
def test_groq_429_cai_no_anthropic_se_configurado(monkeypatch):
    _env(monkeypatch, "groq,anthropic", GROQ_API_KEY="gk", ANTHROPIC_API_KEY="k")
    responses.add(responses.POST, GROQ, status=429)
    monkeypatch.setattr(pia, "_get_client_anthropic", lambda: _ClienteFalso(json.dumps(OK)))
    assert pia.chamar_cadeia("S", "U")[1] == "anthropic:claude-sonnet-5-5"


@responses.activate
def test_erro_nao_vaza_a_chave(monkeypatch):
    _env(monkeypatch, "groq", GROQ_API_KEY="segredo123")
    responses.add(responses.POST, GROQ, status=401, body="nao autorizado")
    with pytest.raises(pia.ErroProvedor) as e:
        pia.chamar_cadeia("S", "U")
    assert "segredo123" not in str(e.value)


@responses.activate
def test_intervalo_minimo_entre_chamadas(monkeypatch):
    _env(monkeypatch, "groq", GROQ_API_KEY="gk", MI_IA_INTERVALO_MIN_MS="2500")
    responses.add(responses.POST, GROQ, json=_resp(json.dumps(OK)))
    esperas = []
    monkeypatch.setattr(pia.time, "sleep", esperas.append)
    pia.chamar_cadeia("S", "U")
    pia.chamar_cadeia("S", "U")
    assert len(esperas) == 1 and 0 < esperas[0] <= 2.5


def test_ler_nomes_padrao_normaliza_e_deduplica():
    assert pia.ler_nomes({}) == ["groq", "openrouter"]
    assert pia.ler_nomes({"MI_IA_PROVEDORES": " Groq, groq ,OpenRouter,,"}) == ["groq", "openrouter"]


def test_padrao_e_gratuito_nunca_anthropic(monkeypatch):
    monkeypatch.delenv("MI_IA_PROVEDORES", raising=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    assert "anthropic" not in pia.ler_nomes({})
    assert pia.MODELO_PADRAO == "openai/gpt-oss-120b"


@pytest.mark.parametrize("cabecalho,texto,esperado", [
    ("12", "", 12.0),
    (None, "Please try again in 6.5s.", 6.5),
    (None, "try again in 7m12s", 432.0),
    (None, "try again in 1h2m3s", 3723.0),
    (None, "try again in 850ms", 0.85),
    (None, "quota exceeded", None),
    ("Wed, 21 Oct 2026 07:28:00 GMT", "", None),
])
def test_ler_espera(cabecalho, texto, esperado):
    assert pia.ler_espera(cabecalho, texto) == esperado


@responses.activate
def test_cota_leva_a_menor_espera_dos_provedores(monkeypatch):
    _env(monkeypatch, "groq,openrouter", GROQ_API_KEY="g", OPENROUTER_API_KEY="o")
    monkeypatch.setenv("MI_IA_INTERVALO_MIN_MS", "0")
    responses.add(responses.POST, GROQ, status=429, headers={"Retry-After": "9"}, body="TPM")
    responses.add(responses.POST, OPENROUTER, status=429, headers={"Retry-After": "4000"}, body="dia")
    with pytest.raises(pia.CotaEsgotada) as e:
        pia.chamar_cadeia("S", "U")
    assert e.value.espera_s == 9.0
