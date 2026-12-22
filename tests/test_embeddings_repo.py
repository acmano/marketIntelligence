import pytest

from core import embeddings_repo as er
from tests.fakes import Banco


@pytest.fixture
def banco(monkeypatch):
    b = Banco()
    monkeypatch.setattr(er, "get_conn", b.get_conn)
    return b


def test_salvar_grava_com_texto(banco):
    assert er.salvar_embedding("a1", [0.1, 0.2], "e5", com_texto=True) is True
    sql, p = banco.execucoes[0]
    assert "com_texto = EXCLUDED.com_texto" in sql and p == ("a1", "[0.1, 0.2]", "e5", True)
    assert er.salvar_embedding("a2", [0.1], "e5") and banco.execucoes[1][1][-1] is False


def test_salvar_devolve_falso_se_o_banco_falha(monkeypatch):
    def quebra():
        raise RuntimeError("fora")

    monkeypatch.setattr(er, "get_conn", quebra)
    assert er.salvar_embedding("a1", [0.1], "e5") is False


def test_pendentes_incluem_embedding_anterior_ao_texto(banco):
    banco.respostas = [(["id", "com_texto"], [(1, True)])]
    assert er.buscar_artigos_nao_vetorizados(4, 50) == [{"id": 1, "com_texto": True}]
    sql, p = banco.execucoes[0]
    assert "e.id IS NULL OR (p.com_texto = TRUE AND e.com_texto = FALSE)" in sql
    assert p == (4, 50)
