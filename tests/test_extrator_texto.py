import json

from core import extrator_texto as ex

PARAGRAFOS = ["Este e o paragrafo numero %d da materia, com informacao suficiente para contar "
              "como texto real do corpo do artigo jornalistico." % i for i in range(12)]


def _html(corpo, extra_head="", extra_body=""):
    return ("<html><head><title>t</title>%s</head><body>"
            "<nav><p>Menu principal com links de navegacao do site inteiro aqui</p></nav>"
            "<header><p>Cabecalho do site com texto longo o bastante para parecer um paragrafo</p></header>"
            "%s%s<footer><p>Rodape com copyright e links institucionais da empresa, longo o bastante.</p></footer>"
            "</body></html>") % (extra_head, corpo, extra_body)


def test_extrai_so_o_corpo_do_article():
    corpo = "<article>%s</article>" % "".join("<p>%s</p>" % p for p in PARAGRAFOS)
    r = ex.extrair(_html(corpo))
    assert r.status == "ok" and r.motivo is None
    assert PARAGRAFOS[0] in r.texto and PARAGRAFOS[-1] in r.texto
    assert "Menu principal" not in r.texto and "Rodape" not in r.texto and "Cabecalho" not in r.texto


def test_ignora_blocos_de_propaganda_e_relacionados():
    corpo = ("<article>%s<div class='related-articles'><p>%s</p></div>"
             "<div class='advert-box'><p>%s</p></div></article>") % (
        "".join("<p>%s</p>" % p for p in PARAGRAFOS),
        "Leia tambem outra materia relacionada que nao faz parte do texto principal aqui",
        "Propaganda patrocinada que ocupa espaco no meio do texto da materia inteira")
    r = ex.extrair(_html(corpo))
    assert "relacionada" not in r.texto and "Propaganda" not in r.texto


def test_usa_jsonld_article_body():
    corpo_ld = " ".join(PARAGRAFOS)
    ld = '<script type="application/ld+json">%s</script>' % json.dumps(
        {"@graph": [{"@type": "NewsArticle", "articleBody": corpo_ld}]})
    r = ex.extrair(_html("<div>pouco</div>", extra_head=ld))
    assert r.status == "ok" and PARAGRAFOS[3] in r.texto


def test_sem_article_usa_paragrafos_do_body():
    r = ex.extrair(_html("<div>%s</div>" % "".join("<p>%s</p>" % p for p in PARAGRAFOS)))
    assert r.status == "ok" and PARAGRAFOS[5] in r.texto


def test_pagina_vazia_e_texto_curto():
    assert ex.extrair("") == ex.Extracao("", "erro", "pagina_vazia")
    r = ex.extrair(_html("<article><p>%s</p></article>" % PARAGRAFOS[0]))
    assert (r.status, r.motivo) == ("erro", "texto_curto")
    assert ex.extrair("<html><body><div></div></body></html>").motivo == "sem_texto"


def test_paywall_por_marcador_com_texto_parcial():
    corpo = "<article><p>%s</p><p>%s</p><div>Subscribe to continue reading this article</div></article>" % (
        PARAGRAFOS[0], PARAGRAFOS[1])
    r = ex.extrair(_html(corpo))
    assert (r.status, r.motivo, r.texto) == ("paywall", "paywall_assinatura", "")


def test_paywall_por_json_ld_nao_gratuito():
    ld = '<script type="application/ld+json">{"@type":"NewsArticle","isAccessibleForFree": false}</script>'
    r = ex.extrair(_html("<article><p>%s</p></article>" % PARAGRAFOS[0], extra_head=ld))
    assert (r.status, r.motivo) == ("paywall", "paywall_assinatura")


def test_bloqueio_anti_robo():
    r = ex.extrair("<html><body><script src='https://ct.captcha-delivery.com/c.js'></script></body></html>")
    assert (r.status, r.motivo) == ("paywall", "bloqueio_anti_robo")


def test_texto_longo_com_marcador_de_assinatura_no_rodape_continua_ok():
    corpo = "<article>%s</article><div>subscribe to continue</div>" % "".join("<p>%s</p>" % p for p in PARAGRAFOS)
    assert ex.extrair(_html(corpo)).status == "ok"


def test_limite_de_tamanho():
    corpo = "<article>%s</article>" % "".join("<p>%s %d</p>" % ("palavra " * 800, i) for i in range(10))
    assert len(ex.extrair(_html(corpo)).texto) <= ex.MAX_CHARS
