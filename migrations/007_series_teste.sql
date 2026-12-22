-- =============================================================================
-- Teste da migration 007 (somente leitura). Rode depois da migracao e da primeira coleta.
--   psql -h 10.107.0.56 -U postgres -d market_intelligence -f /home/mano/projetos/datasul/marketIntelligence/migrations/007_series_teste.sql
-- =============================================================================

-- 1. Cadastro (esperado: 18 series, nenhuma sem sinonimo)
SELECT COUNT(*) AS series FROM mi.serie;
SELECT COUNT(*) AS sem_sinonimo
FROM   mi.serie s WHERE NOT EXISTS (SELECT 1 FROM mi.serie_sinonimo n WHERE n.serie_id = s.id);

-- 2. Depois da coleta: valores por serie (esperado: > 0 em cada)
SELECT s.slug, COUNT(v.data) AS valores, MIN(v.data) AS desde, MAX(v.data) AS ate
FROM   mi.serie s LEFT JOIN mi.serie_valor v ON v.serie_id = s.id
GROUP  BY s.slug ORDER BY s.slug;

-- 3. Resumo usado pelo chat
SELECT slug, data_ref, valor, var_3m, var_6m, var_12m, volatilidade_12m, altas_6m_pct, janelas_6m
FROM   mi.v_serie_resumo ORDER BY slug;
