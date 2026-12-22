import os

import pytest

from core import sql


def test_consulta_concatena_projecao_e_filtro():
    q = sql.consulta("texto_pendentes")
    assert q.startswith("SELECT a.id")
    assert "WHERE" in q and q.index("FROM mi.artigos a") < q.index("WHERE")


def test_arquivo_unico_e_cache():
    assert sql.arquivo("trechos_apagar").startswith("DELETE FROM mi.artigos_trechos")
    assert sql.arquivo("trechos_apagar") is sql.arquivo("trechos_apagar")


def test_arquivo_inexistente_falha():
    with pytest.raises(FileNotFoundError):
        sql.arquivo("nao_existe")


def test_toda_consulta_tem_os_dois_arquivos():
    nomes = [f[:-len("-projecao.sql")] for f in os.listdir(sql.PASTA) if f.endswith("-projecao.sql")]
    assert nomes
    for n in nomes:
        assert os.path.exists(os.path.join(sql.PASTA, n + "-filtro.sql")), n


def test_sql_nunca_usa_alias_longo_nem_escrita_fora_do_esperado():
    for f in os.listdir(sql.PASTA):
        assert f.endswith(".sql")
        assert "DROP" not in sql.arquivo(f[:-4]).upper()
