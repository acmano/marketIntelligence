import os

MIGRACOES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "migrations")


def _ler(nome):
    with open(os.path.join(MIGRACOES, nome), encoding="utf-8") as f:
        return f.read()


def test_migracao_vai_para_384_e_recria_indice():
    sql = _ler("004_embeddings_384_e5.sql")
    assert "TYPE VECTOR(384)" in sql
    assert "TRUNCATE TABLE mi.embeddings" in sql
    assert "USING hnsw (embedding vector_cosine_ops)" in sql
    assert "embeddings_bkp_004" in sql
    assert sql.index("CREATE TABLE IF NOT EXISTS mi.embeddings_bkp_004") < sql.index("TRUNCATE")
    assert sql.strip().endswith("COMMIT;")


def test_rollback_volta_para_1536_restaurando_o_backup():
    sql = _ler("004_embeddings_384_e5_rollback.sql")
    assert "TYPE VECTOR(1536)" in sql
    assert "FROM   mi.embeddings_bkp_004" in sql
    assert "USING hnsw" in sql


def test_sql_de_teste_confere_dimensao_e_indice():
    sql = _ler("004_embeddings_384_e5_teste.sql")
    assert "vector_dims(embedding) <> 384" in sql
    assert "idx_embeddings_hnsw" in sql
    assert "UPDATE" not in sql.upper() and "DELETE" not in sql.upper() and "DROP" not in sql.upper()
