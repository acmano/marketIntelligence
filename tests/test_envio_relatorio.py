import pytest

from core import envio_relatorio as er


class ErroApi(Exception):
    def __init__(self, msg, code=None):
        super().__init__(msg)
        self.code = code


class Fake:
    def __init__(self, dados=None, erro_get=None, entrega=True):
        self.dados, self.erro_get, self.entrega = dados, erro_get, entrega
        self.posts, self.envios = [], []

    def get(self, caminho, params=None):
        assert caminho == "/api/v1/alertas/destinatarios" and params == {"chave": "MI_RELATORIO_SEMANAL"}
        if self.erro_get:
            raise self.erro_get
        return {"data": self.dados}

    def post(self, caminho, corpo=None):
        self.posts.append((caminho, corpo))
        return {"data": {}}

    def enviador(self, **kw):
        self.envios.append(kw)
        if isinstance(self.entrega, Exception):
            raise self.entrega
        return self.entrega


def rodar(f, run_id="scheduled__1"):
    return er.enviar_e_registrar("/tmp/x/rel.pptx", run_id, "22/12/2026", get=f.get, post=f.post,
                                 enviador=f.enviador, agora=lambda: "2026-12-22T10:00:00+00:00",
                                 erro_nao_cadastrado=ErroApi)


def test_ligado_com_destinatarios_envia_com_anexo_e_registra():
    f = Fake({"ligado": True, "emails": ["a@lorenzetti.com.br", " b@lorenzetti.com.br "]})
    assert rodar(f) == {"situacao": "enviado"}
    envio = f.envios[0]
    assert envio["to"] == ["a@lorenzetti.com.br", "b@lorenzetti.com.br"]
    assert envio["files"] == ["/tmp/x/rel.pptx"] and envio["dag_id"] == er.DAG_ID
    caminho, reg = f.posts[0]
    assert caminho == "/api/v1/alertas/MI_RELATORIO_SEMANAL/execucoes"
    assert reg["situacao"] == "enviado" and reg["enviadosQtd"] == reg["destinatariosQtd"] == 2
    assert reg["execucaoExterna"] == "nexus.marketintelligence.powerpoint/scheduled__1/MI_RELATORIO_SEMANAL"
    assert reg["origem"] == "agendada"


def test_desligado_nao_envia_mas_registra():
    f = Fake({"ligado": False, "emails": ["a@lorenzetti.com.br"]})
    assert rodar(f) == {"situacao": "desligado"}
    assert f.envios == [] and f.posts[0][1]["situacao"] == "desligado"


def test_ligado_sem_destinatario():
    f = Fake({"ligado": True, "emails": []})
    assert rodar(f) == {"situacao": "sem_destinatario"}
    assert f.envios == [] and f.posts[0][1]["situacao"] == "sem_destinatario"


def test_falha_de_entrega_registra_e_levanta():
    f = Fake({"ligado": True, "emails": ["a@lorenzetti.com.br"]}, entrega=False)
    with pytest.raises(RuntimeError):
        rodar(f)
    assert f.posts[0][1]["situacao"] == "falha" and "não entregue" in f.posts[0][1]["erro"]


def test_excecao_do_envio_vira_falha_registrada():
    f = Fake({"ligado": True, "emails": ["a@lorenzetti.com.br"]}, entrega=OSError("smtp fora"))
    with pytest.raises(RuntimeError):
        rodar(f)
    assert "smtp fora" in f.posts[0][1]["erro"]


def test_alerta_nao_cadastrado_nao_envia_nem_registra():
    f = Fake(erro_get=ErroApi("404", code="ALERTA_NAO_CADASTRADO"))
    assert rodar(f) == {"situacao": "nao_cadastrado"}
    assert f.envios == [] and f.posts == []


def test_api_fora_levanta_sem_enviar():
    f = Fake(erro_get=ErroApi("503", code="X"))
    with pytest.raises(ErroApi):
        rodar(f)
    assert f.envios == []


def test_execucao_externa_e_email():
    assert er.execucao_externa("d", "r", "C") == "d/r/C"
    assert "22/12/2026" in er.montar_email("x.pptx", "22/12/2026")["assunto"]
