import pytest

from core import texto_pipeline as tp
from core.baixador_texto import Resultado


class Fila:
    """Simula o repositorio: entrega artigos pendentes e some com os ja gravados."""

    def __init__(self, n, fontes=("a", "b")):
        self.pend = [{"id": i, "url": "u%d" % i, "fonte_slug": fontes[i % len(fontes)]} for i in range(n)]
        self.salvos = []
        self.pedidos = []

    def buscar(self, limite=0, score_min=0):
        self.pedidos.append((limite, score_min))
        return list(self.pend[:limite])

    def salvar(self, artigo_id, res):
        self.salvos.append((artigo_id, res.status))
        self.pend = [a for a in self.pend if a["id"] != artigo_id]


@pytest.fixture
def fila(monkeypatch):
    f = Fila(250)
    monkeypatch.setattr(tp.texto_repo, "buscar_pendentes", f.buscar)
    monkeypatch.setattr(tp.texto_repo, "salvar_resultado", f.salvar)
    return f


def _baixar(artigos):
    for a in artigos:
        yield a, Resultado("ok" if a["id"] % 2 == 0 else "paywall", None, None, None, "t")


def test_baixa_em_lotes_ate_o_limite(fila):
    t = tp.baixar_textos_pendentes(limite=120, lote=50, baixar=_baixar)
    assert t["tentados"] == 120 and t["ok"] + t["paywall"] == 120
    assert [p[0] for p in fila.pedidos] == [50, 50, 20]
    assert len(fila.salvos) == 120


def test_limite_zero_baixa_tudo_e_para_quando_acaba(fila):
    t = tp.baixar_textos_pendentes(limite=0, lote=100, baixar=_baixar)
    assert t["tentados"] == 250 and fila.pend == []


def test_repassa_score_min(fila):
    tp.baixar_textos_pendentes(limite=10, lote=10, score_min=4, baixar=_baixar)
    assert fila.pedidos[0] == (10, 4)


def test_para_quando_estoura_o_tempo(fila, monkeypatch):
    relogio = iter([0, 0, 100, 100, 100])
    monkeypatch.setattr(tp.time, "monotonic", lambda: next(relogio))
    t = tp.baixar_textos_pendentes(limite=0, lote=10, tempo_max_s=50, baixar=_baixar)
    assert t["tentados"] == 10


def test_intercala_fontes():
    artigos = [{"id": i, "fonte_slug": "a"} for i in range(3)] + [{"id": 10, "fonte_slug": "b"}]
    assert [a["id"] for a in tp._intercalar(artigos)] == [0, 10, 1, 2]


def test_formatar_e_registrar_contagem(monkeypatch):
    linhas = [{"fonte_slug": "reuters", "total": 10, "com_texto": 1, "paywall": 7, "erro": 1, "pendente": 1}]
    monkeypatch.setattr(tp.texto_repo, "contagem_por_fonte", lambda: linhas)
    texto = tp.formatar_contagem(linhas)
    assert "paywall" in texto.splitlines()[0] and "reuters" in texto.splitlines()[1]
    assert tp.registrar_contagem() == linhas


def test_padrao_cria_limitador_e_disjuntor(fila, monkeypatch):
    usados = {}

    def lote(artigos, limitador, disjuntor=None, **k):
        usados["lim"], usados["disj"] = limitador, disjuntor
        return _baixar(artigos)

    monkeypatch.setattr(tp.baixador_texto, "baixar_lote", lote)
    tp.baixar_textos_pendentes(limite=5, lote=5)
    assert usados["lim"] is not None and usados["disj"] is not None
