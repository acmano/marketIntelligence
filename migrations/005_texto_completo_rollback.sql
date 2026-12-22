-- =============================================================================
-- Rollback da migration 005 -- remove o texto completo e os trechos (MKI-32)
--
-- ATENCAO: apaga os textos baixados e os vetores dos trechos (custam horas para refazer).
-- Resumos e vetores de artigo ja regerados com o texto continuam valendo; so a marca
-- com_texto deixa de existir.
--
-- EXECUTAR (acao do usuario):
--   psql -U postgres -d market_intelligence -f migrations/005_texto_completo_rollback.sql
-- =============================================================================

BEGIN;

DROP TABLE IF EXISTS mi.artigos_trechos;
DROP TABLE IF EXISTS mi.artigos_texto;

ALTER TABLE mi.artigos_processados DROP COLUMN IF EXISTS com_texto;
ALTER TABLE mi.embeddings          DROP COLUMN IF EXISTS com_texto;

COMMIT;
