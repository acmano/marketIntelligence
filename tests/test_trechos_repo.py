import pytest

from core import trechos_repo as tr
from tests.fakes import Banco


@pytest.fixture
def banco(monkeypatch):
    b = Banco()
    monkeypatch.setattr(tr, "get_conn", b.get_conn)
    return b


def test_buscar_artigos_sem_trechos(banco):
    banco.respostas = [(["id", "titulo", "texto_completo"], [(1, "T", "x")])]
    assert tr.buscar_artigos_sem_trechos(4, 10)[0]["id"] == 1
    sql, p = banco.execucoes[0]
    assert "NOT EXISTS" in sql and p == (4, 10)


def test_salvar_trechos_substitui_numa_transacao(banco):
    n = tr.salvar_trechos("a1", ["t0", "t1"], [[0.1], [0.2]], "e5")
    assert n == 2 and banco.commits == 1
    assert banco.sqls[0].startswith("DELETE FROM mi.artigos_trechos")
    assert banco.execucoes[1][1] == ("a1", 0, "t0", "[0.1]", "e5")
    assert banco.execucoes[2][1][1] == 1


def test_buscar_trechos_passa_filtros(banco):
    banco.respostas = [(["artigo_id", "trecho"], [("a", "texto")])]
    r = tr.buscar_trechos([0.5], limite=9, categoria="economia", dias=30, score_min=5)
    assert r == [{"artigo_id": "a", "trecho": "texto"}]
    sql, p = banco.execucoes[0]
    assert "x.embedding <=>" in sql and "ORDER BY" in sql
    assert p == {"vetor": "[0.5]", "limite": 9, "categoria": "economia", "dias": 30, "score_min": 5}
