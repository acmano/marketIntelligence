import sys
import types

import pytest

from core import pipeline_trechos as pt


@pytest.fixture
def amb(monkeypatch):
    e = {"pend": [{"id": i, "texto_completo": "Texto do artigo %d. " % i + "palavra " * 300} for i in range(5)],
         "salvos": [], "pedidos": []}

    def buscar(score_min=4, limite=100):
        e["pedidos"].append(limite)
        return e["pend"][:limite]

    def salvar(aid, trechos, vetores, modelo):
        e["salvos"].append((aid, len(trechos), len(vetores), modelo))
        e["pend"] = [a for a in e["pend"] if a["id"] != aid]

    repo = types.ModuleType("core.trechos_repo")
    repo.buscar_artigos_sem_trechos, repo.salvar_trechos = buscar, salvar
    monkeypatch.setitem(sys.modules, "core.trechos_repo", repo)
    import embeddings.generator as gen
    monkeypatch.setattr(gen, "gerar_embeddings", lambda t, tipo="passage", lote=16: [[0.1] * 384 for _ in t])
    monkeypatch.delenv("MI_TRECHOS_LIMITE_EXEC", raising=False)
    return e


def test_vetoriza_trechos_de_cada_artigo(amb):
    assert pt.gerar_trechos_pendentes(limite=0, lote=2) == 5
    assert len(amb["salvos"]) == 5
    assert all(n > 1 and n == v and m == "multilingual-e5-small" for _, n, v, m in amb["salvos"])
    assert amb["pedidos"][:3] == [2, 2, 2]


def test_respeita_limite_do_ambiente(amb, monkeypatch):
    monkeypatch.setenv("MI_TRECHOS_LIMITE_EXEC", "3")
    assert pt.gerar_trechos_pendentes(lote=10) == 3


def test_falha_no_gerador_nao_gera_laco_infinito(amb, monkeypatch):
    import embeddings.generator as gen

    def quebra(*a, **k):
        raise RuntimeError("modelo fora")

    monkeypatch.setattr(gen, "gerar_embeddings", quebra)
    assert pt.gerar_trechos_pendentes(limite=0, lote=2) == 0
    assert len(amb["pedidos"]) == 1


def test_artigo_sem_trechos_nao_trava(amb):
    amb["pend"] = [{"id": 1, "texto_completo": "   "}]
    assert pt.gerar_trechos_pendentes(limite=0) == 0
