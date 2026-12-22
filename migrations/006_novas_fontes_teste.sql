-- =============================================================================
-- Teste da migration 006 (somente leitura). Rode depois da migracao e de uma coleta.
--   psql -h 10.107.0.56 -U postgres -d market_intelligence -f /home/mano/projetos/datasul/marketIntelligence/migrations/006_novas_fontes_teste.sql
-- =============================================================================

-- 1. As 13 fontes existem, ativas, tipo rss e com url_rss (esperado: 13)
SELECT COUNT(*) AS fontes_novas
FROM   mi.fontes
WHERE  slug IN ('abal', 'brasil-mineral', 'portos-e-navios', 'plastico-moderno', 'mining-copper', 'mining-aluminum', 'mining-iron-ore', 'copper-alliance', 'chemengonline', 'plastics-engineering', 'packaging-dive', 'agencia-brasil-economia', 'infomoney-mercados')
  AND  ativa AND tipo = 'rss' AND url_rss LIKE 'https://%';

-- 2. Nenhuma fonte nova usa o Google Noticias (esperado: 0)
SELECT COUNT(*) AS via_google
FROM   mi.fontes
WHERE  slug IN ('abal', 'brasil-mineral', 'portos-e-navios', 'plastico-moderno', 'mining-copper', 'mining-aluminum', 'mining-iron-ore', 'copper-alliance', 'chemengonline', 'plastics-engineering', 'packaging-dive', 'agencia-brasil-economia', 'infomoney-mercados') AND url_rss LIKE '%news.google.com%';

-- 3. Depois da primeira coleta: artigos por fonte nova (esperado: > 0 em cada)
SELECT f.slug, COUNT(a.id) AS artigos, MAX(a.created_at) AS ultimo
FROM   mi.fontes f LEFT JOIN mi.artigos a ON a.fonte_id = f.id
WHERE  f.slug IN ('abal', 'brasil-mineral', 'portos-e-navios', 'plastico-moderno', 'mining-copper', 'mining-aluminum', 'mining-iron-ore', 'copper-alliance', 'chemengonline', 'plastics-engineering', 'packaging-dive', 'agencia-brasil-economia', 'infomoney-mercados')
GROUP  BY f.slug ORDER BY f.slug;

-- 4. Depois do download do texto: situacao por fonte nova (visao do MKI-32)
SELECT f.slug, t.status, COUNT(*) AS qtd
FROM   mi.fontes f
JOIN   mi.artigos a ON a.fonte_id = f.id
JOIN   mi.artigos_texto t ON t.artigo_id = a.id
WHERE  f.slug IN ('abal', 'brasil-mineral', 'portos-e-navios', 'plastico-moderno', 'mining-copper', 'mining-aluminum', 'mining-iron-ore', 'copper-alliance', 'chemengonline', 'plastics-engineering', 'packaging-dive', 'agencia-brasil-economia', 'infomoney-mercados')
GROUP  BY f.slug, t.status ORDER BY f.slug, t.status;

-- 5. ABIQUIM e ABIPLAST no feed direto (esperado: 2)
SELECT COUNT(*) AS feeds_diretos
FROM   mi.fontes
WHERE  slug IN ('abiquim', 'abiplast') AND url_rss LIKE '%/noticias/feed/';
