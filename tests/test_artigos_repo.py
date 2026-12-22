import pytest

from core import artigos_repo as ar
from tests.fakes import Banco


@pytest.fixture
def banco(monkeypatch):
    b = Banco()
    monkeypatch.setattr(ar, "get_conn", b.get_conn)
    return b


def test_nao_processados_traz_texto_completo_quando_ok(banco):
    banco.respostas = [(["id", "titulo", "texto_completo"], [(1, "T", "corpo")])]
    r = ar.buscar_nao_processados(limite=7)
    assert r[0]["texto_completo"] == "corpo"
    sql, p = banco.execucoes[0]
    assert "LEFT JOIN mi.artigos_texto t ON t.artigo_id = a.id AND t.status = 'ok'" in " ".join(sql.split())
    assert "a.processado = FALSE" in sql and p == (7,)


def test_marcar_processado(banco):
    ar.marcar_processado("a1")
    assert banco.sqls == ["UPDATE mi.artigos SET processado = TRUE WHERE id = %s"] and banco.commits == 1


def test_salvar_artigos_nao_duplica_materia_que_ja_veio_pelo_google(banco):
    ar.salvar_artigos([ar.ArtigoNovo(fonte_id="f1", titulo="T", url="https://abiquim.org.br/noticia/t")])
    sql, p = banco.execucoes[0]
    plano = " ".join(sql.split())
    assert plano.startswith("INSERT INTO mi.artigos") and plano.endswith("ON CONFLICT (url) DO NOTHING")
    assert "t.url_real = %(url)s::text" in plano and "a.url LIKE 'https://news.google.com/%%'" in plano
    assert p["fonte_id"] == "f1" and p["url"] == "https://abiquim.org.br/noticia/t" and banco.commits == 1
