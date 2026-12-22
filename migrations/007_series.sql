-- =============================================================================
-- Migration 007 -- series numericas de preco e indice (MKI-34)
--
-- Noticia nao responde "probabilidade de alta do polipropileno": o chat precisa de numeros.
--   mi.serie           cadastro das series (provedor, codigo no provedor, unidade, limitacao)
--   mi.serie_sinonimo  palavras da pergunta que puxam a serie para o contexto do chat
--   mi.serie_valor     os valores (um por data; a coleta atualiza revisoes)
--   mi.v_serie_resumo  ultimo valor, variacao 3/6/12 meses, volatilidade e frequencia historica de
--                      alta em 6 meses; unica conta, usada pelo chat do agente e pela nexusApi
-- So fontes gratuitas e sem chave: World Bank Pink Sheet, FRED (CSV), BCB SGS e Comex Stat (MDIC).
-- NAO HA fonte gratuita do preco de resina no mercado brasileiro: o que existe e o preco medio de
-- IMPORTACAO (FOB) e o indice de resinas dos EUA, ambos rotulados na coluna limitacao.
--
-- So objetos novos. Idempotente (IF NOT EXISTS / ON CONFLICT DO NOTHING).
--
-- EXECUTAR (acao do usuario; nada aqui foi aplicado):
--   psql -h 10.107.0.56 -U postgres -d market_intelligence -v ON_ERROR_STOP=1 -1 -f /home/mano/projetos/datasul/marketIntelligence/migrations/007_series.sql
-- DEPOIS: migrations/007_series_teste.sql
-- ROLLBACK: migrations/007_series_rollback.sql
-- =============================================================================

BEGIN;

CREATE TABLE IF NOT EXISTS mi.serie (
    id          SERIAL        PRIMARY KEY,
    slug        VARCHAR(60)   NOT NULL UNIQUE,
    nome        VARCHAR(120)  NOT NULL,
    provedor    VARCHAR(12)   NOT NULL CHECK (provedor IN ('pinksheet', 'fred', 'bcb', 'comexstat')),
    codigo      VARCHAR(80)   NOT NULL,
    unidade     VARCHAR(30)   NOT NULL,
    frequencia  CHAR(1)       NOT NULL CHECK (frequencia IN ('D', 'M')),
    tipo_valor  VARCHAR(10)   NOT NULL DEFAULT 'nivel' CHECK (tipo_valor IN ('nivel', 'variacao')),
    limitacao   TEXT,
    url_fonte   TEXT          NOT NULL,
    ativa       BOOLEAN       NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS mi.serie_sinonimo (
    serie_id  INTEGER      NOT NULL REFERENCES mi.serie(id) ON DELETE CASCADE,
    termo     VARCHAR(60)  NOT NULL,
    PRIMARY KEY (serie_id, termo)
);

CREATE TABLE IF NOT EXISTS mi.serie_valor (
    serie_id    INTEGER        NOT NULL REFERENCES mi.serie(id) ON DELETE CASCADE,
    data        DATE           NOT NULL,
    valor       NUMERIC(18,6)  NOT NULL,
    coletado_em TIMESTAMPTZ    NOT NULL DEFAULT NOW(),
    PRIMARY KEY (serie_id, data)
);

INSERT INTO mi.serie (slug, nome, provedor, codigo, unidade, frequencia, tipo_valor, limitacao, url_fonte) VALUES
('brent', 'Petroleo Brent', 'pinksheet', 'Crude oil, Brent', 'US$/barril', 'M', 'nivel', 'Media mensal internacional.', 'https://www.worldbank.org/en/research/commodity-markets'),
('gas-natural-eua', 'Gas natural (EUA)', 'pinksheet', 'Natural gas, US', 'US$/mmbtu', 'M', 'nivel', 'Referencia dos EUA; nao e a tarifa de gas no Brasil.', 'https://www.worldbank.org/en/research/commodity-markets'),
('gas-natural-europa', 'Gas natural (Europa)', 'pinksheet', 'Natural gas, Europe', 'US$/mmbtu', 'M', 'nivel', 'Referencia europeia; nao e a tarifa de gas no Brasil.', 'https://www.worldbank.org/en/research/commodity-markets'),
('cobre', 'Cobre', 'pinksheet', 'Copper', 'US$/t', 'M', 'nivel', 'Cotacao internacional (LME), sem premio, frete ou impostos.', 'https://www.worldbank.org/en/research/commodity-markets'),
('aluminio', 'Aluminio', 'pinksheet', 'Aluminum', 'US$/t', 'M', 'nivel', 'Cotacao internacional (LME), sem premio, frete ou impostos.', 'https://www.worldbank.org/en/research/commodity-markets'),
('zinco', 'Zinco', 'pinksheet', 'Zinc', 'US$/t', 'M', 'nivel', 'Cotacao internacional (LME), sem premio, frete ou impostos.', 'https://www.worldbank.org/en/research/commodity-markets'),
('niquel', 'Niquel', 'pinksheet', 'Nickel', 'US$/t', 'M', 'nivel', 'Cotacao internacional (LME), sem premio, frete ou impostos.', 'https://www.worldbank.org/en/research/commodity-markets'),
('estanho', 'Estanho', 'pinksheet', 'Tin', 'US$/t', 'M', 'nivel', 'Cotacao internacional (LME), sem premio, frete ou impostos.', 'https://www.worldbank.org/en/research/commodity-markets'),
('minerio-ferro', 'Minerio de ferro', 'pinksheet', 'Iron ore, cfr spot', 'US$/dmtu', 'M', 'nivel', 'Minerio, nao o preco do aco.', 'https://www.worldbank.org/en/research/commodity-markets'),
('ppi-resinas-eua', 'Indice de precos ao produtor de resinas plasticas (EUA)', 'fred', 'WPU066', 'indice 1982=100', 'M', 'nivel', 'Indice dos EUA; nao e preco no Brasil nem de uma resina especifica.', 'https://fred.stlouisfed.org/series/WPU066'),
('ppi-termoplasticos-eua', 'Indice de precos ao produtor de termoplasticos (EUA)', 'fred', 'WPU0662', 'indice 1982=100', 'M', 'nivel', 'Indice dos EUA para o grupo de termoplasticos (inclui PP, PE, PVC); nao separa o polipropileno.', 'https://fred.stlouisfed.org/series/WPU0662'),
('importacao-polipropileno', 'Polipropileno: preco medio de importacao do Brasil', 'comexstat', '39021020', 'US$ FOB/kg', 'M', 'nivel', 'Valor FOB dividido pelo peso das importacoes (NCM 3902.10.20); NAO e o preco no mercado interno (sem frete, seguro, impostos) e varia com o mix de origens e tipos.', 'https://comexstat.mdic.gov.br'),
('importacao-polietileno', 'Polietileno de alta densidade: preco medio de importacao do Brasil', 'comexstat', '39012029', 'US$ FOB/kg', 'M', 'nivel', 'Valor FOB dividido pelo peso das importacoes (NCM 3901.20.29); NAO e o preco no mercado interno.', 'https://comexstat.mdic.gov.br'),
('importacao-pvc', 'PVC (suspensao): preco medio de importacao do Brasil', 'comexstat', '39041010', 'US$ FOB/kg', 'M', 'nivel', 'Valor FOB dividido pelo peso das importacoes (NCM 3904.10.10); NAO e o preco no mercado interno.', 'https://comexstat.mdic.gov.br'),
('importacao-abs', 'ABS: preco medio de importacao do Brasil', 'comexstat', '39033020', 'US$ FOB/kg', 'M', 'nivel', 'Valor FOB dividido pelo peso das importacoes (NCM 3903.30.20); NAO e o preco no mercado interno.', 'https://comexstat.mdic.gov.br'),
('usd-brl', 'Dolar (venda, PTAX)', 'bcb', '1', 'R$/US$', 'D', 'nivel', NULL, 'https://www3.bcb.gov.br/sgspub'),
('ipca', 'IPCA (variacao no mes)', 'bcb', '433', '% no mes', 'M', 'variacao', NULL, 'https://www3.bcb.gov.br/sgspub'),
('igpm', 'IGP-M (variacao no mes)', 'bcb', '189', '% no mes', 'M', 'variacao', NULL, 'https://www3.bcb.gov.br/sgspub')
ON CONFLICT (slug) DO NOTHING;

-- Sinonimos: minusculas, sem acento, palavra(s) inteira(s).
INSERT INTO mi.serie_sinonimo (serie_id, termo)
SELECT s.id, t.termo
FROM  (VALUES
  ('brent', 'brent,petroleo,oil'),
  ('gas-natural-eua', 'gas natural'),
  ('gas-natural-europa', 'gas natural'),
  ('cobre', 'cobre,copper,latao'),
  ('aluminio', 'aluminio,aluminum,aluminium'),
  ('zinco', 'zinco,zinc,latao,zamac'),
  ('niquel', 'niquel,nickel,inox'),
  ('estanho', 'estanho'),
  ('minerio-ferro', 'minerio de ferro,aco,siderurgia,iron ore'),
  ('ppi-resinas-eua', 'resina,resinas,plastico,plasticos'),
  ('ppi-termoplasticos-eua', 'resina,resinas,plastico,plasticos,termoplasticos,polipropileno,polietileno,pvc'),
  ('importacao-polipropileno', 'polipropileno,pp,polypropylene,resina,resinas'),
  ('importacao-polietileno', 'polietileno,pead,polyethylene,resina,resinas'),
  ('importacao-pvc', 'pvc,resina,resinas'),
  ('importacao-abs', 'abs,resina,resinas'),
  ('usd-brl', 'dolar,cambio,usd'),
  ('ipca', 'ipca,inflacao'),
  ('igpm', 'igp m,igpm,inflacao')
) AS v(slug, termos)
JOIN  mi.serie s ON s.slug = v.slug
CROSS JOIN LATERAL unnest(string_to_array(v.termos, ',')) AS t(termo)
ON CONFLICT (serie_id, termo) DO NOTHING;

CREATE OR REPLACE VIEW mi.v_serie_resumo AS
WITH mensal AS (          -- um valor por mes: o da ultima data do mes
    SELECT DISTINCT ON (serie_id, date_trunc('month', data))
           serie_id, date_trunc('month', data)::date AS mes, data, valor
    FROM   mi.serie_valor
    ORDER  BY serie_id, date_trunc('month', data), data DESC
), ult AS (
    SELECT DISTINCT ON (serie_id) serie_id, mes, data, valor
    FROM   mensal ORDER BY serie_id, mes DESC
)
SELECT s.id AS serie_id, s.slug, s.nome, s.provedor, s.unidade, s.frequencia, s.tipo_valor,
       s.limitacao, s.url_fonte, u.data AS data_ref, u.valor::float8 AS valor,
       v.var_3m, v.var_6m, v.var_12m, x.volatilidade_12m, f.altas_6m_pct, f.janelas_6m,
       ARRAY(SELECT termo::text FROM mi.serie_sinonimo n WHERE n.serie_id = s.id ORDER BY termo) AS sinonimos
FROM   mi.serie s
JOIN   ult u ON u.serie_id = s.id
CROSS  JOIN LATERAL (
    -- nivel: variacao % contra o mes N atras; variacao (IPCA): acumulado dos N meses
    SELECT MAX(r.pct) FILTER (WHERE r.n = 3) AS var_3m,
           MAX(r.pct) FILTER (WHERE r.n = 6) AS var_6m,
           MAX(r.pct) FILTER (WHERE r.n = 12) AS var_12m
    FROM (
        SELECT n.n,
               CASE WHEN s.tipo_valor = 'nivel' THEN
                   ((u.valor / NULLIF((SELECT m.valor FROM mensal m WHERE m.serie_id = s.id
                       AND m.mes = (u.mes - make_interval(months => n.n))::date), 0) - 1) * 100)::float8
               ELSE
                   (SELECT CASE WHEN COUNT(*) = n.n
                                THEN (exp(SUM(ln(1 + m.valor::float8 / 100))) - 1) * 100 END
                    FROM mensal m WHERE m.serie_id = s.id
                     AND m.mes > (u.mes - make_interval(months => n.n))::date)
               END AS pct
        FROM (VALUES (3), (6), (12)) AS n(n)
    ) r
) v
CROSS  JOIN LATERAL (
    -- desvio-padrao das variacoes mensais dos ultimos 12 meses (pontos percentuais)
    SELECT stddev_samp(CASE WHEN s.tipo_valor = 'nivel'
                            THEN ((m.valor / NULLIF(p.valor, 0) - 1) * 100)::float8
                            ELSE m.valor::float8 END) AS volatilidade_12m
    FROM   mensal m
    JOIN   mensal p ON p.serie_id = m.serie_id AND p.mes = (m.mes - INTERVAL '1 month')::date
    WHERE  m.serie_id = s.id AND m.mes > (u.mes - INTERVAL '12 months')::date
) x
CROSS  JOIN LATERAL (
    -- nos ultimos 60 meses, em quantas janelas de 6 meses o valor terminou acima (so para nivel)
    SELECT (100.0 * COUNT(*) FILTER (WHERE m.valor > p.valor) / NULLIF(COUNT(*), 0))::float8 AS altas_6m_pct,
           COUNT(*)::int AS janelas_6m
    FROM   mensal m
    JOIN   mensal p ON p.serie_id = m.serie_id AND p.mes = (m.mes - INTERVAL '6 months')::date
    WHERE  s.tipo_valor = 'nivel' AND m.serie_id = s.id AND m.mes > (u.mes - INTERVAL '60 months')::date
) f
WHERE  s.ativa;

GRANT SELECT, INSERT, UPDATE, DELETE ON mi.serie, mi.serie_sinonimo, mi.serie_valor TO mi_app;
GRANT USAGE ON SEQUENCE mi.serie_id_seq TO mi_app;
GRANT SELECT ON mi.v_serie_resumo TO mi_app;

COMMIT;
