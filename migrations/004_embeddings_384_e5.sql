-- =============================================================================
-- Migration 004 -- mi.embeddings passa de vector(1536) para vector(384)
--
-- Motivo: o Market Intelligence usa só IA gratuita. Os vetores deixam de vir da OpenAI
-- (text-embedding-3-small, 1536 dim) e passam a ser gerados localmente pelo modelo
-- multilingual-e5-small (384 dim), o mesmo do Nexus.
--
-- Vetores de modelos diferentes NÃO são comparáveis: as linhas antigas são esvaziadas e
-- regeradas pela tarefa gerar_embeddings da DAG nexus.marketintelligence.processamento.
-- Antes de esvaziar, as linhas antigas ficam em mi.embeddings_bkp_004 (só para o rollback;
-- pode ser apagada depois: DROP TABLE mi.embeddings_bkp_004;).
--
-- EXECUTAR (ação do usuário; nada aqui foi aplicado):
--   psql -U postgres -d market_intelligence -f migrations/004_embeddings_384_e5.sql
-- DEPOIS: migrations/004_embeddings_384_e5_teste.sql
-- ROLLBACK: migrations/004_embeddings_384_e5_rollback.sql
--
-- Enquanto os vetores não forem regerados o chat do agente não acha artigos similares.
-- Ordem segura: aplicar a migração, atualizar o código/dependências e disparar a DAG.
-- A função mi.buscar_similares não precisa mudar (a dimensão do parâmetro não faz parte
-- da assinatura no pgvector).
-- =============================================================================

BEGIN;

-- Trava contra reaplicação: se já é 384, esvaziar apagaria vetores bons.
DO $$
BEGIN
    IF (SELECT atttypmod FROM pg_attribute
        WHERE attrelid = 'mi.embeddings'::regclass AND attname = 'embedding') = 384 THEN
        RAISE EXCEPTION 'mi.embeddings já é vector(384): migração 004 já aplicada';
    END IF;
END $$;

CREATE TABLE IF NOT EXISTS mi.embeddings_bkp_004 AS
    SELECT * FROM mi.embeddings;

DROP INDEX IF EXISTS mi.idx_embeddings_hnsw;
DROP INDEX IF EXISTS mi.idx_mi_embeddings_hnsw;

TRUNCATE TABLE mi.embeddings;

ALTER TABLE mi.embeddings
    ALTER COLUMN embedding TYPE VECTOR(384);

CREATE INDEX idx_embeddings_hnsw
    ON mi.embeddings
    USING hnsw (embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);

COMMENT ON COLUMN mi.embeddings.embedding IS
    'Vetor de 384 dimensões — modelo multilingual-e5-small (local, gratuito; "passage: " nos artigos, "query: " nas perguntas)';

COMMIT;
