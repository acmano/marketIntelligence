import os
import re

from core import series_fontes, series_contexto

MIGRACOES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "migrations")


def _ler(nome):
    with open(os.path.join(MIGRACOES, nome), encoding="utf-8") as f:
        return f.read()


def _series():
    return re.findall(r"^\('([a-z0-9-]+)', '[^']+', '(\w+)', '([^']+)', '[^']+', '([DM])'",
                      _ler("007_series.sql"), re.M)


def test_18_series_com_provedor_que_tem_coletor():
    s = _series()
    assert len(s) == 18 and len({x[0] for x in s}) == 18
    assert {x[1] for x in s} == set(series_fontes.BUSCADORES)


def test_toda_serie_tem_sinonimo_normalizado():
    pares = dict(re.findall(r"^  \('([a-z0-9-]+)', '([^']+)'\),?$", _ler("007_series.sql"), re.M))
    assert set(pares) == {x[0] for x in _series()}
    for termos in pares.values():
        for t in termos.split(","):
            assert series_contexto.normalizar(t) == " %s " % t


def test_idempotente_e_sem_alterar_o_que_existe():
    sql = _ler("007_series.sql")
    assert sql.count("CREATE TABLE IF NOT EXISTS") == 3 and "CREATE OR REPLACE VIEW" in sql
    assert len(re.findall(r"^ON CONFLICT", sql, re.M)) == 2 and sql.strip().endswith("COMMIT;")
    assert not re.search(r"\b(DROP|DELETE FROM|UPDATE mi|ALTER)\b", sql)


def test_rollback_apaga_so_os_objetos_novos():
    sql = _ler("007_series_rollback.sql")
    assert re.findall(r"DROP \w+\s+IF EXISTS (mi\.\w+)", sql) == [
        "mi.v_serie_resumo", "mi.serie_valor", "mi.serie_sinonimo", "mi.serie"]


def test_sql_de_teste_e_somente_leitura():
    sql = _ler("007_series_teste.sql").upper()
    assert not re.search(r"\b(INSERT|UPDATE|DELETE|DROP|TRUNCATE)\b", sql)
