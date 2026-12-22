-- Rollback da migration 006 -- remove as fontes novas (MKI-34)
--
-- Fonte que ja tem artigos coletados nao pode ser apagada (FK restrict): fica DESATIVADA.
-- Fonte sem artigos e apagada.
--
-- EXECUTAR (acao do usuario):
--   psql -h 10.107.0.56 -U postgres -d market_intelligence -v ON_ERROR_STOP=1 -1 -f /home/mano/projetos/datasul/marketIntelligence/migrations/006_novas_fontes_rollback.sql
-- =============================================================================

BEGIN;

UPDATE mi.fontes SET ativa = FALSE
WHERE slug IN ('abal', 'brasil-mineral', 'portos-e-navios', 'plastico-moderno', 'mining-copper', 'mining-aluminum', 'mining-iron-ore', 'copper-alliance', 'chemengonline', 'plastics-engineering', 'packaging-dive', 'agencia-brasil-economia', 'infomoney-mercados');

DELETE FROM mi.fontes f
WHERE f.slug IN ('abal', 'brasil-mineral', 'portos-e-navios', 'plastico-moderno', 'mining-copper', 'mining-aluminum', 'mining-iron-ore', 'copper-alliance', 'chemengonline', 'plastics-engineering', 'packaging-dive', 'agencia-brasil-economia', 'infomoney-mercados')
  AND NOT EXISTS (SELECT 1 FROM mi.artigos a WHERE a.fonte_id = f.id);

UPDATE mi.fontes SET url_rss = 'https://news.google.com/rss/search?q=site:abiquim.org.br&hl=pt-BR&gl=BR&ceid=BR:pt-419'
WHERE  slug = 'abiquim';

UPDATE mi.fontes SET url_rss = 'https://news.google.com/rss/search?q=site:abiplast.org.br&hl=pt-BR&gl=BR&ceid=BR:pt-419'
WHERE  slug = 'abiplast';

COMMIT;
