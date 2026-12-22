import pytest
import responses

from scrapers import rss_scrapers as r

URL = "https://exemplo.com/feed"

RSS = """<?xml version="1.0"?><rss version="2.0"><channel><title>x</title>
<item><title>Cobre sobe em Londres</title><link>https://exemplo.com/a</link>
<description>resumo a</description><pubDate>Mon, 21 Dec 2026 10:00:00 +0000</pubDate></item>
<item><title>Filme bate recorde</title><link>https://exemplo.com/b</link>
<description>cinema</description><pubDate>Mon, 21 Dec 2026 11:00:00 -0300</pubDate></item>
</channel></rss>"""

ATOM = """<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom"><title>x</title>
<entry><title>Selic</title><id>1</id><link rel="alternate" href="https://exemplo.com/c"/>
<updated>2026-12-22T14:37:37-03:00</updated><content type="html">&lt;p&gt;texto&lt;/p&gt;</content></entry>
</feed>"""

RDF = """<?xml version="1.0"?><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
xmlns="http://purl.org/rss/1.0/"><channel rdf:about="x"><title>x</title></channel>
<item rdf:about="https://exemplo.com/d"><title>Tarifa</title><link>https://exemplo.com/d</link></item></rdf:RDF>"""


@responses.activate
def test_rss_traz_titulo_url_resumo_e_data_utc():
    responses.add(responses.GET, URL, body=RSS)
    artigos = r._parse_feed("s", "Fonte", URL)
    assert [a.url for a in artigos] == ["https://exemplo.com/a", "https://exemplo.com/b"]
    assert artigos[0].texto_bruto == "resumo a"
    assert artigos[0].data_publicacao.isoformat() == "2026-12-21T10:00:00+00:00"
    assert artigos[1].data_publicacao.isoformat() == "2026-12-21T14:00:00+00:00"


@responses.activate
def test_feed_e_pedido_com_agente_identificado():
    responses.add(responses.GET, URL, body=RSS)
    r._parse_feed("s", "Fonte", URL)
    assert "LorenzettiNewsReader" in responses.calls[0].request.headers["User-Agent"]


@responses.activate
def test_atom_sem_published_usa_updated():
    responses.add(responses.GET, URL, body=ATOM)
    (a,) = r._parse_feed("s", "Fonte", URL)
    assert a.data_publicacao.isoformat() == "2026-12-22T17:37:37+00:00"
    assert a.url == "https://exemplo.com/c"


@responses.activate
def test_rdf_sem_data_entra_com_data_nula():
    responses.add(responses.GET, URL, body=RDF)
    (a,) = r._parse_feed("s", "Fonte", URL)
    assert a.titulo == "Tarifa" and a.data_publicacao is None


@responses.activate
def test_filtro_de_termos_descarta_o_que_nao_interessa():
    responses.add(responses.GET, URL, body=RSS)
    artigos = r._parse_feed("s", "Fonte", URL, termos=("cobre",))
    assert [a.titulo for a in artigos] == ["Cobre sobe em Londres"]


@responses.activate
def test_sem_filtro_traz_todas():
    responses.add(responses.GET, URL, body=RSS)
    assert len(r._parse_feed("s", "Fonte", URL, termos=None)) == 2


@responses.activate
def test_basic_auth_e_enviada():
    responses.add(responses.GET, URL, body=RSS)
    r._parse_feed("s", "Fonte", URL, usuario="u", senha="p")
    assert responses.calls[0].request.headers["Authorization"].startswith("Basic ")


@responses.activate
def test_http_erro_levanta_para_o_retry_da_base():
    responses.add(responses.GET, URL, status=403)
    with pytest.raises(Exception):
        r._parse_feed("s", "Fonte", URL)


def test_sem_url_rss_devolve_vazio():
    assert r._parse_feed("s", "Fonte", None) == []


@responses.activate
def test_scraper_generico_aplica_filtro_da_fonte(monkeypatch):
    responses.add(responses.GET, URL, body=RSS)

    class _F:
        nome, url_rss, rss_usuario, rss_senha = "Agencia", URL, None, None

    sc = r.RssGenericScraper("agencia-brasil-economia")
    monkeypatch.setattr(r.RssGenericScraper, "fonte", property(lambda self: _F()))
    assert [a.titulo for a in sc.coletar()] == ["Cobre sobe em Londres"]
