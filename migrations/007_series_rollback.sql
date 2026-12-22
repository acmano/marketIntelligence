-- =============================================================================
-- Rollback da migration 007 (apaga as series e os valores coletados; a coleta os recria).
--   psql -h 10.107.0.56 -U postgres -d market_intelligence -v ON_ERROR_STOP=1 -1 -f /home/mano/projetos/datasul/marketIntelligence/migrations/007_series_rollback.sql
-- =============================================================================
BEGIN;

DROP VIEW  IF EXISTS mi.v_serie_resumo;
DROP TABLE IF EXISTS mi.serie_valor;
DROP TABLE IF EXISTS mi.serie_sinonimo;
DROP TABLE IF EXISTS mi.serie;

COMMIT;
