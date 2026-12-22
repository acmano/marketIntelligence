import base64
import json

import pytest
import requests
import responses

from core import google_news as g

ID_NOVO = "CBMiAAAAAAAAAAAAAAAAAAAA"
LINK = "https://news.google.com/rss/articles/%s?oc=5" % ID_NOVO
REAL = "https://www.exemplo.com/materia-1"
PAGINA = '<c-wiz><div data-n-a-sg="ASSINATURA" data-n-a-ts="1700000000"></div></c-wiz>'


def _resposta_batch(url):
    interno = json.dumps(["garturlres", url, 1])
    return ")]}'\n\n" + json.dumps([["wrb.fr", "Fbv4je", interno, None, None, None, "generic"]])


def test_extrair_id_e_host():
    assert g.eh_link_google(LINK) and not g.eh_link_google(REAL)
    assert g.extrair_id(LINK) == ID_NOVO
    assert g.extrair_id("https://news.google.com/read/%s" % ID_NOVO) == ID_NOVO
    assert g.extrair_id("https://news.google.com/") is None


def test_decodifica_formato_antigo_offline():
    bruto = b"\x08\x13\x22\x1e" + b"https://www.exemplo.com/a" + b"\xd2\x01\x00"
    aid = base64.urlsafe_b64encode(bruto).decode().rstrip("=")
    assert g.decodificar_offline(aid) == "https://www.exemplo.com/a"


def test_formato_novo_nao_decodifica_offline():
    bruto = b"\x08\x13\x22\x10AU_yqLNxxxxxxxx"
    aid = base64.urlsafe_b64encode(bruto).decode().rstrip("=")
    assert g.decodificar_offline(aid) is None
    assert g.decodificar_offline("!!!") is None


@responses.activate
def test_resolve_via_batchexecute():
    responses.add(responses.GET, "https://news.google.com/rss/articles/" + ID_NOVO, body=PAGINA)
    responses.add(responses.POST, g.URL_BATCH, body=_resposta_batch(REAL))
    assert g.resolver_url(LINK, requests.Session()) == REAL
    corpo = responses.calls[1].request.body
    assert "ASSINATURA" in corpo and "1700000000" in corpo


def test_link_que_nao_e_do_google_volta_igual():
    assert g.resolver_url(REAL, requests.Session()) == REAL


@responses.activate
def test_sem_assinatura_cai_no_redirecionamento():
    for caminho in ("rss/articles", "articles"):
        responses.add(responses.GET, "https://news.google.com/%s/%s" % (caminho, ID_NOVO), body="vazio")
    responses.add(responses.GET, LINK, status=302, headers={"Location": REAL})
    responses.add(responses.GET, REAL, body="ok")
    assert g.resolver_url(LINK, requests.Session()) == REAL


@responses.activate
def test_falha_total_levanta_com_motivo():
    for caminho in ("rss/articles", "articles"):
        responses.add(responses.GET, "https://news.google.com/%s/%s" % (caminho, ID_NOVO), body="vazio")
    responses.add(responses.GET, LINK, body="consent")
    with pytest.raises(g.ResolucaoErro) as e:
        g.resolver_url(LINK, requests.Session())
    assert e.value.motivo == "google_sem_assinatura"


@responses.activate
def test_batchexecute_http_erro_e_resposta_invalida():
    responses.add(responses.GET, "https://news.google.com/rss/articles/" + ID_NOVO, body=PAGINA)
    responses.add(responses.POST, g.URL_BATCH, status=429)
    with pytest.raises(g.ResolucaoErro) as e:
        g.resolver_via_batchexecute(requests.Session(), ID_NOVO)
    assert e.value.motivo == "google_http_429"
    responses.replace(responses.POST, g.URL_BATCH, body="lixo\n\nnao-json")
    with pytest.raises(g.ResolucaoErro) as e:
        g.resolver_via_batchexecute(requests.Session(), ID_NOVO)
    assert e.value.motivo == "google_resposta_invalida"


def test_link_google_sem_id():
    with pytest.raises(g.ResolucaoErro):
        g.resolver_url("https://news.google.com/topics/x", requests.Session())
