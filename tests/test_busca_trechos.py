from core import busca_trechos as bt


def _art(i):
    return {"artigo_id": i, "titulo": "T%s" % i, "url": "u", "resumo_pt": "R", "categoria": "economia",
            "relevancia": 8, "tom": "neutro", "fonte_nome": "F", "data_publicacao": None, "similaridade": 0.8}


def _trecho(i, ordem, sim=0.7):
    d = _art(i)
    d.update(trecho_ordem=ordem, trecho="texto %s.%s" % (i, ordem), similaridade=sim)
    return d


def test_anexa_ate_dois_trechos_aos_artigos_encontrados():
    achados = [_trecho("a", 0), _trecho("a", 1), _trecho("a", 2)]
    r = bt.enriquecer_com_trechos([_art("a"), _art("b")], [0.1], buscar=lambda *a, **k: achados)
    assert [t["texto"] for t in r[0]["trechos"]] == ["texto a.0", "texto a.1"]
    assert r[1]["trechos"] == []


def test_trechos_de_artigos_novos_viram_artigos_extras_limitados():
    achados = [_trecho(i, 0, 0.9 - i / 100) for i in range(10, 16)]
    r = bt.enriquecer_com_trechos([_art("a")], [0.1], extras=3, buscar=lambda *a, **k: achados)
    assert [x["artigo_id"] for x in r] == ["a", 10, 11, 12]
    assert r[1]["trechos"][0]["texto"] == "texto 10.0" and r[1]["titulo"] == "T10"
    assert r[1]["similaridade"] == 0.8


def test_repassa_filtros_para_a_busca():
    vistos = {}
    bt.enriquecer_com_trechos([], [0.1], top_k=8, categoria="economia", dias=30,
                              buscar=lambda v, **k: vistos.update(k) or [])
    assert vistos == {"limite": 24, "categoria": "economia", "dias": 30}


def test_sem_falhar_devolve_os_artigos_se_a_busca_quebra(monkeypatch):
    def quebra(*a, **k):
        raise RuntimeError("tabela inexistente")

    arts = [_art("a")]
    assert bt.enriquecer_sem_falhar(arts, [0.1], buscar=quebra) is arts
