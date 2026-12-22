import pytest

from core import processados_repo as pr
from tests.fakes import Banco

RES = {"artigo_id": "a1", "resumo_pt": "r", "categoria": "economia", "relevancia_score": 6,
       "tom": "neutro", "entidades": {"paises": ["Brasil"]}, "modelo_ia": "groq:x"}


@pytest.fixture
def banco(monkeypatch):
    b = Banco()
    monkeypatch.setattr(pr, "get_conn", b.get_conn)
    return b


def test_grava_com_texto_e_marca_artigo(banco):
    assert pr.salvar_processado(dict(RES, com_texto=True)) is True
    sql, p = banco.execucoes[0]
    assert "com_texto        = EXCLUDED.com_texto" in sql
    assert p[-1] is True and p[0] == "a1" and "Brasil" in p[5]
    assert "UPDATE mi.artigos SET processado = TRUE" in banco.sqls[1]
    assert banco.commits == 1


def test_sem_com_texto_grava_falso(banco):
    pr.salvar_processado(dict(RES))
    assert banco.execucoes[0][1][-1] is False


def test_salvar_lote_conta_so_os_que_deram_certo(monkeypatch):
    monkeypatch.setattr(pr, "salvar_processado", lambda r: r["artigo_id"] != "ruim")
    assert pr.salvar_lote([{"artigo_id": "a"}, {"artigo_id": "ruim"}, {"artigo_id": "b"}]) == 2


def test_erro_no_banco_devolve_falso(monkeypatch):
    def quebra():
        raise RuntimeError("banco fora")

    monkeypatch.setattr(pr, "get_conn", quebra)
    assert pr.salvar_processado(dict(RES)) is False
