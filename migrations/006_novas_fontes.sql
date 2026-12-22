-- =============================================================================
-- Migration 006 -- novas fontes de coleta, feeds diretos (MKI-34)
--
-- Ate aqui toda fonte era um feed do Google Noticias; Reuters, Bloomberg, FT e Plastics News
-- bloqueiam a leitura do texto (~90% das materias). Estas 13 fontes abertas tem RSS proprio e
-- texto legivel (testado com o baixador do MKI-32). A coleta nao precisa de codigo novo por
-- fonte: tipo 'rss' + url_rss e o RssGenericScraper atende. Agencia Brasil e InfoMoney sao
-- generalistas: o filtro por palavras-chave esta em scrapers/filtros_fontes.py (por slug).
--
-- ABIQUIM e ABIPLAST (ja cadastradas, via Google Noticias) passam ao feed direto na MESMA linha
-- (mesmo slug: o historico fica). O repositorio de artigos nao duplica a materia ja coletada
-- pelo link do Google (core/queries/artigos_inserir-filtro.sql). Idempotente.
--
-- EXECUTAR (acao do usuario; nada aqui foi aplicado):
--   psql -h 10.107.0.56 -U postgres -d market_intelligence -v ON_ERROR_STOP=1 -1 -f /home/mano/projetos/datasul/marketIntelligence/migrations/006_novas_fontes.sql
-- DEPOIS: migrations/006_novas_fontes_teste.sql
-- ROLLBACK: migrations/006_novas_fontes_rollback.sql
-- =============================================================================

BEGIN;

INSERT INTO mi.fontes (nome, slug, url_base, url_rss, tipo, categoria, ativa) VALUES
('ABAL - Associacao Brasileira do Aluminio', 'abal', 'https://abal.org.br', 'https://abal.org.br/feed', 'rss', 'setor_nacional', TRUE),
('Brasil Mineral', 'brasil-mineral', 'https://www.brasilmineral.com.br', 'https://www.brasilmineral.com.br/feed', 'rss', 'setor_nacional', TRUE),
('Portos e Navios', 'portos-e-navios', 'https://www.portosenavios.com.br', 'https://www.portosenavios.com.br/feed', 'rss', 'comercio_exterior', TRUE),
('Plastico Moderno', 'plastico-moderno', 'https://www.plastico.com.br', 'https://www.plastico.com.br/feed', 'rss', 'industria_plastica', TRUE),
('Mining.com - Copper', 'mining-copper', 'https://www.mining.com/commodity/copper/', 'https://www.mining.com/commodity/copper/feed/', 'rss', 'economia_global', TRUE),
('Mining.com - Aluminum', 'mining-aluminum', 'https://www.mining.com/commodity/aluminum/', 'https://www.mining.com/commodity/aluminum/feed/', 'rss', 'economia_global', TRUE),
('Mining.com - Iron Ore e Aco', 'mining-iron-ore', 'https://www.mining.com/commodity/iron-ore/', 'https://www.mining.com/commodity/iron-ore/feed/', 'rss', 'economia_global', TRUE),
('Copper Development Association', 'copper-alliance', 'https://copper.org', 'https://www.copper.org/rss', 'rss', 'economia_global', TRUE),
('Chemical Engineering', 'chemengonline', 'https://www.chemengonline.com', 'https://www.chemengonline.com/feed/', 'rss', 'petroquimica', TRUE),
('Plastics Engineering (SPE)', 'plastics-engineering', 'https://www.plasticsengineering.org', 'https://www.plasticsengineering.org/feed', 'rss', 'industria_plastica', TRUE),
('Packaging Dive', 'packaging-dive', 'https://www.packagingdive.com', 'https://www.packagingdive.com/feeds/news/', 'rss', 'industria_plastica', TRUE),
('Agencia Brasil - Economia', 'agencia-brasil-economia', 'https://agenciabrasil.ebc.com.br/economia', 'https://agenciabrasil.ebc.com.br/rss/economia/feed.xml', 'rss', 'setor_nacional', TRUE),
('InfoMoney', 'infomoney-mercados', 'https://www.infomoney.com.br', 'https://www.infomoney.com.br/feed', 'rss', 'setor_nacional', TRUE)
ON CONFLICT (slug) DO NOTHING;

UPDATE mi.fontes SET url_rss = 'https://abiquim.org.br/noticias/feed/'
WHERE  slug = 'abiquim' AND url_rss IS DISTINCT FROM 'https://abiquim.org.br/noticias/feed/';

UPDATE mi.fontes SET url_rss = 'https://www.abiplast.org.br/noticias/feed/'
WHERE  slug = 'abiplast' AND url_rss IS DISTINCT FROM 'https://www.abiplast.org.br/noticias/feed/';

COMMIT;
