import pytest

from core import texto_repo
from core.baixador_texto import Resultado
from tests.fakes import Banco


@pytest.fixture
def banco(monkeypatch):
    b = Banco()
    monkeypatch.setattr(texto_repo, "get_conn", b.get_conn)
    return b


def test_buscar_pendentes_usa_limites_do_ambiente(banco, monkeypatch):
    monkeypatch.setenv("MI_TEXTO_MAX_TENTATIVAS", "5")
    banco.respostas = [(["id", "url"], [(1, "u")])]
    assert texto_repo.buscar_pendentes(limite=10, score_min=4) == [{"id": 1, "url": "u"}]
    sql, params = banco.execucoes[0]
    assert "artigos_texto" in sql and "t.tentativas < %(max_tentativas)s" in sql
    assert params == {"limite": 10, "score_min": 4, "max_tentativas": 5,
                      "horas_retentativa": texto_repo.HORAS_RETENTATIVA_PADRAO}


def test_max_tentativas_invalido_volta_ao_padrao(monkeypatch):
    monkeypatch.setenv("MI_TEXTO_MAX_TENTATIVAS", "abc")
    assert texto_repo.max_tentativas() == 3


def test_salvar_resultado_ok_grava_texto(banco):
    texto_repo.salvar_resultado("a1", Resultado("ok", None, "https://x/y", "x", "corpo"))
    sql, p = banco.execucoes[0]
    assert "ON CONFLICT (artigo_id) DO UPDATE" in sql and "tentativas + 1" in sql
    assert (p["artigo_id"], p["status"], p["texto"], p["tamanho"]) == ("a1", "ok", "corpo", 5)
    assert banco.commits == 1


def test_salvar_resultado_paywall_nao_guarda_texto(banco):
    texto_repo.salvar_resultado("a2", Resultado("paywall", "acesso_negado_http_403", "u", "d", "lixo"))
    p = banco.execucoes[0][1]
    assert p["texto"] is None and p["tamanho"] == 0 and p["motivo"] == "acesso_negado_http_403"


def test_contagem_por_fonte(banco):
    cols = ["fonte_slug", "fonte_nome", "total", "com_texto", "paywall", "erro", "pendente"]
    banco.respostas = [(cols, [("reuters", "Reuters", 10, 1, 7, 1, 1)])]
    linhas = texto_repo.contagem_por_fonte(tentativas_max=3)
    assert linhas[0]["paywall"] == 7 and linhas[0]["pendente"] == 1
    sql, p = banco.execucoes[0]
    assert "GROUP BY f.slug" in sql and p == {"max_tentativas": 3}
