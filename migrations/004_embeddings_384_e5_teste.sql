-- =============================================================================
-- Teste da migration 004 (somente leitura). Rode depois da migração e de novo depois
-- de a DAG regerar os vetores.
--   psql -U postgres -d market_intelligence -f migrations/004_embeddings_384_e5_teste.sql
-- =============================================================================

-- 1. A coluna é vector(384)? (esperado: 384)
SELECT a.atttypmod AS dimensoes_da_coluna
FROM   pg_attribute a
WHERE  a.attrelid = 'mi.embeddings'::regclass
  AND  a.attname  = 'embedding';

-- 2. O índice HNSW existe e é de cosseno? (esperado: 1 linha)
SELECT indexname, indexdef
FROM   pg_indexes
WHERE  schemaname = 'mi' AND tablename = 'embeddings' AND indexname = 'idx_embeddings_hnsw'
  AND  indexdef ILIKE '%hnsw%vector_cosine_ops%';

-- 3. Backup das linhas antigas (esperado: 4424 na primeira execução)
SELECT COUNT(*) AS linhas_no_backup FROM mi.embeddings_bkp_004;

-- 4. Progresso da regeração: logo após a migração 0 linhas; ao final, igual aos artigos
--    com score >= MI_SCORE_MIN_EMBEDDING (padrão 4). Modelo esperado: só multilingual-e5-small.
SELECT modelo, COUNT(*) AS vetores
FROM   mi.embeddings
GROUP  BY modelo;

SELECT COUNT(*) AS artigos_sem_vetor
FROM   mi.artigos_processados p
LEFT   JOIN mi.embeddings e ON e.artigo_id = p.artigo_id
WHERE  p.relevancia_score >= 4 AND e.id IS NULL;

-- 5. Nenhuma linha com dimensão errada (esperado: 0)
SELECT COUNT(*) AS dimensao_errada
FROM   mi.embeddings
WHERE  vector_dims(embedding) <> 384;
