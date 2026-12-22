import os

MIGRACOES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "migrations")


def _ler(nome):
    with open(os.path.join(MIGRACOES, nome), encoding="utf-8") as f:
        return f.read()


def test_migracao_cria_tabelas_colunas_e_indice():
    sql = _ler("005_texto_completo.sql")
    assert "CREATE TABLE IF NOT EXISTS mi.artigos_texto" in sql
    assert "CHECK (status IN ('ok', 'paywall', 'erro'))" in sql
    assert "CREATE TABLE IF NOT EXISTS mi.artigos_trechos" in sql and "VECTOR(384)" in sql
    assert "USING hnsw (embedding vector_cosine_ops)" in sql
    assert "ALTER TABLE mi.artigos_processados ADD COLUMN IF NOT EXISTS com_texto" in sql
    assert "ALTER TABLE mi.embeddings          ADD COLUMN IF NOT EXISTS com_texto" in sql
    assert "GRANT SELECT, INSERT, UPDATE, DELETE ON mi.artigos_texto, mi.artigos_trechos TO mi_app" in sql
    assert "TRUNCATE" not in sql and "DROP TABLE" not in sql
    assert sql.strip().endswith("COMMIT;")


def test_rollback_remove_o_que_a_migracao_criou():
    sql = _ler("005_texto_completo_rollback.sql")
    for item in ("DROP TABLE IF EXISTS mi.artigos_trechos", "DROP TABLE IF EXISTS mi.artigos_texto",
                 "DROP COLUMN IF EXISTS com_texto"):
        assert item in sql


def test_sql_de_teste_e_somente_leitura():
    sql = _ler("005_texto_completo_teste.sql").upper()
    assert "COM_TEXTO" in sql and "VECTOR_DIMS" in sql
    for proibido in ("UPDATE ", "DELETE ", "DROP ", "INSERT ", "TRUNCATE"):
        assert proibido not in sql


def test_colunas_usadas_pelas_queries_existem_na_migracao():
    sql = _ler("005_texto_completo.sql")
    from core import sql as q
    for coluna in ("tentativas", "ultima_tentativa", "url_real", "dominio", "tamanho", "obtido_em"):
        assert coluna in sql and coluna in q.consulta("texto_salvar") + q.consulta("texto_pendentes") + q.consulta("texto_contagem_fonte")
