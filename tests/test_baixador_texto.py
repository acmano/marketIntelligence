import pytest
import requests
import responses

from core import baixador_texto as b
from core import google_news as g

REAL = "https://www.exemplo.com/materia"
PAR = "".join("<p>Paragrafo %d da materia com texto suficiente para ser corpo de verdade do artigo.</p>" % i
              for i in range(15))
HTML = "<html><body><article>%s</article></body></html>" % PAR


class Relogio:
    def __init__(self):
        self.t = 0.0
        self.dormiu = []

    def agora(self):
        return self.t

    def dormir(self, s):
        self.dormiu.append(s)
        self.t += s


def _limitador(intervalo=3.0, **kw):
    r = Relogio()
    return b.LimitadorDominio(intervalo, relogio=r.agora, dormir=r.dormir, **kw), r


def test_limitador_espaca_chamadas_do_mesmo_dominio_e_nao_o_de_outros():
    lim, r = _limitador(3.0)
    assert lim.aguardar("a.com") == 0
    assert lim.aguardar("a.com") == pytest.approx(3.0)
    assert lim.aguardar("b.com") == 0
    assert lim.aguardar("a.com") == pytest.approx(3.0)
    assert r.dormiu == [pytest.approx(3.0), pytest.approx(3.0)]


def test_limitador_intervalo_por_dominio():
    lim, _ = _limitador(3.0, intervalos={"news.google.com": 0.5})
    lim.aguardar("news.google.com")
    assert lim.aguardar("news.google.com") == pytest.approx(0.5)


def test_disjuntor_abre_apos_negados_seguidos_e_fecha_com_sucesso():
    d = b.DisjuntorDominio(limite=2)
    d.negado("x"); assert not d.aberto("x")
    d.negado("x"); assert d.aberto("x") and not d.aberto("y")
    d.liberado("x"); assert not d.aberto("x")


@responses.activate
def test_baixa_texto_ok():
    responses.add(responses.GET, REAL, body=HTML, content_type="text/html; charset=utf-8")
    lim, _ = _limitador()
    r = b.baixar_texto(REAL, lim)
    assert r.status == "ok" and r.dominio == "www.exemplo.com" and r.url_real == REAL
    assert "Paragrafo 3" in r.texto


@responses.activate
def test_http_401_403_e_paywall_e_abre_o_disjuntor():
    responses.add(responses.GET, REAL, status=403)
    lim, _ = _limitador()
    d = b.DisjuntorDominio(limite=2)
    assert b.baixar_texto(REAL, lim, disjuntor=d).motivo == "acesso_negado_http_403"
    b.baixar_texto(REAL, lim, disjuntor=d)
    n = len(responses.calls)
    r = b.baixar_texto(REAL, lim, disjuntor=d)
    assert (r.status, r.motivo) == ("paywall", "acesso_negado_dominio")
    assert len(responses.calls) == n  # nao bateu no site de novo


@responses.activate
def test_outros_erros_http_viram_erro():
    responses.add(responses.GET, REAL, status=404)
    r = b.baixar_texto(REAL, _limitador()[0])
    assert (r.status, r.motivo) == ("erro", "http_404")


@responses.activate
def test_pdf_nao_e_html():
    responses.add(responses.GET, REAL, body=b"%PDF-1.7", content_type="application/pdf")
    assert b.baixar_texto(REAL, _limitador()[0]).motivo == "conteudo_nao_html"


@responses.activate
def test_redirecionamento_para_login_e_paywall():
    responses.add(responses.GET, REAL, status=302, headers={"Location": "https://login.exemplo.com/u/login?x=1"})
    responses.add(responses.GET, "https://login.exemplo.com/u/login?x=1", body="<html>login</html>")
    r = b.baixar_texto(REAL, _limitador()[0])
    assert (r.status, r.motivo) == ("paywall", "redirecionou_login")


@responses.activate
def test_timeout_e_erro_de_rede_e_falha_de_resolucao():
    responses.add(responses.GET, REAL, body=requests.Timeout())
    assert b.baixar_texto(REAL, _limitador()[0]).motivo == "timeout"
    responses.replace(responses.GET, REAL, body=requests.ConnectionError())
    assert b.baixar_texto(REAL, _limitador()[0]).motivo == "rede_ConnectionError"
    link = "https://news.google.com/rss/articles/CBMiAAAAAAAAAAAAAAAAAAAA"
    for caminho in ("rss/articles", "articles"):
        responses.add(responses.GET, "https://news.google.com/%s/CBMiAAAAAAAAAAAAAAAAAAAA" % caminho, body="x")
    responses.add(responses.GET, link, body="x")
    r = b.baixar_texto(link, _limitador()[0])
    assert r.status == "erro" and r.motivo.startswith("resolucao_")


def test_foi_para_login():
    assert b._foi_para_login("https://a.com/x", "https://a.com/login?next=x")
    assert not b._foi_para_login("https://a.com/x", "https://a.com/x")
    assert not b._foi_para_login("https://a.com/subscribe/x", "https://a.com/subscribe/y")


@responses.activate
def test_baixar_lote_devolve_um_resultado_por_artigo_na_ordem():
    for i in range(3):
        responses.add(responses.GET, REAL + str(i), body=HTML)
    lim, _ = _limitador(0.0)
    arts = [{"id": i, "url": REAL + str(i)} for i in range(3)]
    saida = list(b.baixar_lote(arts, lim, trabalhadores=2))
    assert [a["id"] for a, _ in saida] == [0, 1, 2]
    assert all(r.status == "ok" for _, r in saida)
