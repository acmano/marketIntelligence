from datetime import date

from core import series_contexto as ctx


def _r(slug, sinonimos, **k):
    base = {"slug": slug, "nome": slug.title(), "provedor": "comexstat", "unidade": "US$/kg",
            "frequencia": "M", "tipo_valor": "nivel", "limitacao": "Nao e preco interno.",
            "url_fonte": "https://x", "data_ref": date(2026, 11, 1), "valor": 1234.5, "var_3m": 2.0,
            "var_6m": -3.25, "var_12m": None, "volatilidade_12m": 4.0, "altas_6m_pct": 55.0,
            "janelas_6m": 54, "sinonimos": sinonimos}
    base.update(k)
    return base


PP = _r("pp", ["polipropileno", "pp", "resina"])
COBRE = _r("cobre", ["cobre", "latao"])


def test_casa_palavra_inteira_sem_acento():
    r = ctx.series_da_pergunta("Probabilidade de alta do Polipropileno (PP)?", [COBRE, PP])
    assert [s["slug"] for s in r] == ["pp"]
    assert ctx.series_da_pergunta("e o latão?", [COBRE, PP])[0]["slug"] == "cobre"
    assert ctx.series_da_pergunta("suprimentos e apps", [COBRE, PP]) == []


def test_limite_de_series():
    muitas = [_r("s%d" % i, ["cobre"]) for i in range(20)]
    assert len(ctx.series_da_pergunta("cobre", muitas)) == ctx.MAX_SERIES


def test_formato_brasileiro_com_fonte_data_e_limitacao():
    t = ctx.formatar_serie(PP)
    assert "Ultimo: 1.234,50 US$/kg em 11/2026 | Fonte: comexstat (https://x)" in t
    assert "3 meses: +2,0% | 6 meses: -3,2% | 12 meses: s/d" in t
    assert "55% das 54 janelas" in t and "Limitacao: Nao e preco interno." in t


def test_variacao_e_acumulada_e_sem_frequencia_historica():
    t = ctx.formatar_serie(_r("ipca", ["ipca"], tipo_valor="variacao", altas_6m_pct=None,
                             limitacao=None, frequencia="D"))
    assert "Variacao (acumulado)" in t and "Frequencia" not in t and "Limitacao" not in t
    assert "em 01/11/2026" in t


def test_bloco_vazio_quando_banco_falha_ou_nada_casa(monkeypatch):
    monkeypatch.setattr(ctx.series_repo, "listar_resumos", lambda: [PP])
    assert ctx.bloco_series("polipropileno").startswith("[Serie: Pp]")
    assert ctx.bloco_series("futebol") == ""

    def quebra():
        raise RuntimeError("relation does not exist")
    monkeypatch.setattr(ctx.series_repo, "listar_resumos", quebra)
    assert ctx.bloco_series("polipropileno") == ""
