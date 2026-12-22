import os
import re

from scrapers import filtros_fontes

MIGRACOES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "migrations")


def _ler(nome):
    with open(os.path.join(MIGRACOES, nome), encoding="utf-8") as f:
        return f.read()


def _linhas():
    return re.findall(r"^\('([^']+)', '([^']+)', '([^']+)', '([^']+)', 'rss', '([^']+)', TRUE\)",
                      _ler("006_novas_fontes.sql"), re.M)


def test_migracao_insere_13_fontes_rss_idempotente():
    sql = _ler("006_novas_fontes.sql")
    assert len(_linhas()) == 13
    assert "ON CONFLICT (slug) DO NOTHING" in sql
    assert "DELETE" not in sql and "DROP" not in sql
    assert sql.strip().endswith("COMMIT;")


def test_slugs_e_nomes_unicos_e_dentro_do_limite_da_coluna():
    linhas = _linhas()
    assert len({l[1] for l in linhas}) == 13 and len({l[0] for l in linhas}) == 13
    for nome, slug, base, rss, _ in linhas:
        assert len(slug) <= 50 and len(nome) <= 100
        assert re.match(r"^[a-z0-9-]+$", slug)
        assert base.startswith("https://") and rss.startswith("https://")
        assert "news.google.com" not in rss


def test_categorias_existem_no_enum():
    validas = {"petroquimica", "industria_plastica", "comercio_exterior", "economia_global",
               "geopolitica", "setor_nacional"}
    assert {l[4] for l in _linhas()} <= validas


def test_nao_repete_fonte_ja_cadastrada():
    existentes = {"reuters-commodities", "icis", "plastics-news", "bloomberg", "financial-times",
                  "world-bank", "trademap", "abiplast", "abiquim"}
    assert not existentes & {l[1] for l in _linhas()}


def test_fontes_filtradas_existem_na_migracao():
    assert set(filtros_fontes.FILTROS) <= {l[1] for l in _linhas()}


def test_rollback_desativa_e_apaga_so_as_novas():
    sql = _ler("006_novas_fontes_rollback.sql")
    for l in _linhas():
        assert "'%s'" % l[1] in sql
    assert "SET ativa = FALSE" in sql and "NOT EXISTS (SELECT 1 FROM mi.artigos" in sql


def test_sql_de_teste_e_somente_leitura():
    sql = _ler("006_novas_fontes_teste.sql").upper()
    assert "FONTES_NOVAS" in sql and "ARTIGOS_TEXTO" in sql
    for proibido in ("UPDATE ", "DELETE ", "DROP ", "INSERT ", "TRUNCATE"):
        assert proibido not in sql


def test_abiquim_e_abiplast_trocam_so_o_feed_na_mesma_linha_e_o_rollback_volta():
    ida, volta = _ler("006_novas_fontes.sql"), _ler("006_novas_fontes_rollback.sql")
    updates = re.findall(r"UPDATE mi\.fontes SET (\w+) = '([^']+)'\s+WHERE\s+slug = '(\w+)'", ida)
    assert [(c, u) for c, _, u in updates] == [("url_rss", "abiquim"), ("url_rss", "abiplast")]
    for _, url, slug in updates:
        assert "news.google.com" not in url
        assert "site:%s.org.br" % slug in volta
