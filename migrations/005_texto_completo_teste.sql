-- =============================================================================
-- Teste da migration 005 (somente leitura). Rode depois da migracao e durante o backfill.
--   psql -U postgres -d market_intelligence -f migrations/005_texto_completo_teste.sql
-- =============================================================================

-- 1. As tabelas e colunas novas existem? (esperado: 2 tabelas, 2 colunas)
SELECT COUNT(*) AS tabelas_novas
FROM   information_schema.tables
WHERE  table_schema = 'mi' AND table_name IN ('artigos_texto', 'artigos_trechos');

SELECT table_name, column_name
FROM   information_schema.columns
WHERE  table_schema = 'mi' AND column_name = 'com_texto'
  AND  table_name IN ('artigos_processados', 'embeddings');

-- 2. O indice HNSW dos trechos existe e e de cosseno? (esperado: 1 linha)
SELECT indexname FROM pg_indexes
WHERE  schemaname = 'mi' AND tablename = 'artigos_trechos'
  AND  indexdef ILIKE '%hnsw%vector_cosine_ops%';

-- 3. Status validos (esperado: 0 linhas fora de ok/paywall/erro) e dimensao dos trechos (0)
SELECT COUNT(*) AS status_invalido
FROM   mi.artigos_texto WHERE status NOT IN ('ok', 'paywall', 'erro');

SELECT COUNT(*) AS dimensao_errada
FROM   mi.artigos_trechos WHERE vector_dims(embedding) <> 384;

-- 4. Todo status 'ok' tem texto; paywall/erro tem motivo (esperado: 0 e 0)
SELECT COUNT(*) AS ok_sem_texto
FROM   mi.artigos_texto WHERE status = 'ok' AND (texto IS NULL OR tamanho = 0);

SELECT COUNT(*) AS falha_sem_motivo
FROM   mi.artigos_texto WHERE status <> 'ok' AND motivo IS NULL;

-- 5. Progresso por status e o que falta reprocessar
SELECT status, COUNT(*) AS artigos, ROUND(AVG(tamanho)) AS tamanho_medio
FROM   mi.artigos_texto GROUP BY status ORDER BY status;

SELECT COUNT(*) AS com_texto_a_reprocessar
FROM   mi.artigos_texto t
JOIN   mi.artigos_processados p ON p.artigo_id = t.artigo_id
WHERE  t.status = 'ok' AND p.com_texto = FALSE;
