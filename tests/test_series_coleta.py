from datetime import date

import pytest

from core import series_coleta as sc

SERIES = [{"id": 1, "slug": "cobre", "provedor": "pinksheet", "codigo": "Copper"},
          {"id": 2, "slug": "usd", "provedor": "bcb", "codigo": "1"}]


@pytest.fixture
def salvos(monkeypatch):
    s = []
    monkeypatch.setattr(sc.series_repo, "listar_ativas", lambda f: SERIES)
    monkeypatch.setattr(sc.series_repo, "salvar_valores", lambda i, v: s.append((i, v)) or len(v))
    return s


def test_grava_cada_serie_do_provedor(monkeypatch, salvos):
    ponto = [(date(2026, 11, 1), 1.0)]
    monkeypatch.setattr(sc.series_fontes, "BUSCADORES", {
        "pinksheet": lambda s, c, h: {"Copper": ponto}, "bcb": lambda s, c, h: {"1": ponto}})
    assert sc.coletar_series("M") == {"cobre": 1, "usd": 1}
    assert [i for i, _ in salvos] == [1, 2]


def test_provedor_que_falha_nao_derruba_o_outro(monkeypatch, salvos):
    def quebra(s, c, h):
        raise IOError("fora")
    monkeypatch.setattr(sc.series_fontes, "BUSCADORES", {
        "pinksheet": quebra, "bcb": lambda s, c, h: {"1": [(date(2026, 1, 1), 1.0)]}})
    with pytest.raises(RuntimeError, match="pinksheet"):
        sc.coletar_series("M")
    assert [i for i, _ in salvos] == [2]


def test_serie_sem_dado_e_falha(monkeypatch, salvos):
    monkeypatch.setattr(sc.series_fontes, "BUSCADORES", {
        "pinksheet": lambda s, c, h: {}, "bcb": lambda s, c, h: {}})
    with pytest.raises(RuntimeError, match="cobre"):
        sc.coletar_series("M")
    assert salvos == []
