-- =============================================================================
-- Rollback da migration 004 -- volta mi.embeddings para vector(1536)
--
-- Restaura as linhas antigas (OpenAI text-embedding-3-small) de mi.embeddings_bkp_004.
-- Só use junto com o código antigo (embeddings via OpenAI); com o código novo o modelo
-- gravado é multilingual-e5-small (384 dim). Linhas geradas depois da 004 são descartadas.
--
-- EXECUTAR (ação do usuário):
--   psql -U postgres -d market_intelligence -f migrations/004_embeddings_384_e5_rollback.sql
-- =============================================================================

BEGIN;

DO $$
BEGIN
    IF to_regclass('mi.embeddings_bkp_004') IS NULL THEN
        RAISE EXCEPTION 'mi.embeddings_bkp_004 não existe: não há o que restaurar';
    END IF;
END $$;

DROP INDEX IF EXISTS mi.idx_embeddings_hnsw;

TRUNCATE TABLE mi.embeddings;

ALTER TABLE mi.embeddings
    ALTER COLUMN embedding TYPE VECTOR(1536);

INSERT INTO mi.embeddings (id, artigo_id, embedding, modelo, gerado_em)
SELECT id, artigo_id, embedding, modelo, gerado_em
FROM   mi.embeddings_bkp_004;

CREATE INDEX idx_embeddings_hnsw
    ON mi.embeddings
    USING hnsw (embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);

COMMENT ON COLUMN mi.embeddings.embedding IS
    'Vetor de 1536 dimensões — modelo text-embedding-3-small (OpenAI)';

COMMIT;
