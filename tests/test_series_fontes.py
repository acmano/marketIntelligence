"""Leitores das series com respostas reais gravadas em tests/fixtures (sem rede)."""
import json
import os
from datetime import date

import pytest
import responses

from core import series_fontes as sf

FIX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")


def _ler(nome, modo="r"):
    with open(os.path.join(FIX, nome), modo) as f:
        return f.read()


def test_pink_sheet_le_as_colunas_pedidas_pelo_cabecalho():
    r = sf.ler_pink_sheet(_ler("pink_sheet.xlsx", "rb"), ["Crude oil, Brent", "Copper", "Nao existe"])
    assert set(r) == {"Crude oil, Brent", "Copper"}
    assert r["Copper"][-1] == (date(2026, 11, 1), 13109.0)
    assert r["Crude oil, Brent"][-1] == (date(2026, 11, 1), 95.3)


def test_pink_sheet_respeita_a_data_inicial():
    r = sf.ler_pink_sheet(_ler("pink_sheet.xlsx", "rb"), ["Copper"], desde=date(2026, 11, 1))
    assert [d for d, _ in r["Copper"]] == [date(2026, 11, 1)]


def test_url_do_pink_sheet_vem_da_pagina():
    u = "https://thedocs.worldbank.org/en/doc/abc/related/CMO-Historical-Data-Monthly.xlsx"
    assert sf.url_pink_sheet('<a href="%s">x</a>' % u) == u
    with pytest.raises(ValueError):
        sf.url_pink_sheet("<html></html>")


def test_fred_csv_e_resposta_errada():
    r = sf.ler_fred(_ler("fred_wpu066.csv"))
    assert r[-1] == (date(2026, 11, 1), 287.29) and len(r) == 3
    assert sf.ler_fred("observation_date,X\n2026-01-01,.\n") == []
    with pytest.raises(ValueError):
        sf.ler_fred("<html>bloqueado</html>")


def test_bcb_json():
    assert sf.ler_bcb(json.loads(_ler("bcb_usd.json")))[-1] == (date(2026, 12, 22), 5.6635)


def test_comex_divide_fob_por_peso():
    r = sf.ler_comex(json.loads(_ler("comex.json")))
    assert r["39021020"][-1] == (date(2026, 11, 1), round(39219367 / 29213195, 6))
    assert len(r["39033020"]) == 2
    assert sf.ler_comex({"data": {"list": [{"coNcm": "1", "year": "2026", "monthNumber": "01",
                                            "metricFOB": "10", "metricKG": "0"}]}}) == {}


@responses.activate
def test_buscar_bcb_limita_o_intervalo_a_dez_anos():
    responses.add(responses.GET, sf.BCB_SGS % "1", body=_ler("bcb_usd.json"))
    r = sf.buscar_bcb(__import__("requests").Session(), ["1"], date(2026, 12, 22))
    assert len(r["1"]) == 3
    assert "dataInicial=01%2F01%2F2017" in responses.calls[0].request.url


@responses.activate
def test_buscar_comex_pede_todos_os_ncm_de_uma_vez():
    responses.add(responses.POST, sf.COMEX, body=_ler("comex.json"))
    sf.buscar_comexstat(__import__("requests").Session(), ["39021020", "39033020"], date(2026, 12, 22))
    corpo = json.loads(responses.calls[0].request.body)
    assert corpo["filters"][0]["values"] == ["39021020", "39033020"]
    assert corpo["period"] == {"from": "2015-01", "to": "2026-12"}


def test_um_buscador_por_provedor_da_migracao():
    assert set(sf.BUSCADORES) == {"pinksheet", "fred", "bcb", "comexstat"}
