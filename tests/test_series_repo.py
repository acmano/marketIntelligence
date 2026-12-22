from datetime import date

import pytest

from core import series_repo as sr
from tests.fakes import Banco


@pytest.fixture
def banco(monkeypatch):
    b = Banco()
    monkeypatch.setattr(sr, "get_conn", b.get_conn)
    return b


def test_listar_ativas_por_frequencia(banco):
    banco.respostas = [(["id", "slug", "provedor", "codigo"], [(1, "cobre", "pinksheet", "Copper")])]
    assert sr.listar_ativas("M")[0]["slug"] == "cobre"
    assert banco.execucoes[0][1] == ("M",) and "WHERE ativa AND frequencia = %s" in banco.sqls[0]


def test_salvar_valores_e_upsert(banco):
    sr.salvar_valores(1, [(date(2026, 1, 1), 2.0), (date(2026, 2, 1), 3.0)])
    assert len(banco.execucoes) == 2 and banco.commits == 1
    assert "ON CONFLICT (serie_id, data) DO UPDATE" in banco.sqls[0]
    assert "IS DISTINCT FROM" in banco.sqls[0]


def test_listar_resumos_le_a_view(banco):
    banco.respostas = [(["slug"], [("cobre",)])]
    assert sr.listar_resumos() == [{"slug": "cobre"}]
    assert "FROM mi.v_serie_resumo" in banco.sqls[0]
