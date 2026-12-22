-- =============================================================================
-- Migration 005 -- texto completo das noticias (MKI-32)
--
-- Ate aqui mi.artigos.texto_bruto so tem o HTML do link do Google Noticias (~400 caracteres).
-- Esta migracao cria:
--   mi.artigos_texto    texto completo da materia + status por artigo
--                       (ok / paywall / erro), motivo, tentativas e data
--   mi.artigos_trechos  trechos (chunks) do texto com vetor e5 (384 dim), para o chat achar
--                       e citar o PARAGRAFO relevante, nao so o titulo
--   mi.artigos_processados.com_texto  TRUE quando a classificacao/resumo usou o texto completo
--   mi.embeddings.com_texto           TRUE quando o vetor do artigo (titulo + resumo) foi
--                                     gerado depois do resumo feito com o texto completo
-- As colunas com_texto = FALSE marcam o que ainda precisa ser reprocessado.
--
-- Nada e apagado ou alterado nos dados existentes; so tabelas e colunas novas. Idempotente.
--
-- EXECUTAR (acao do usuario; nada aqui foi aplicado):
--   psql -U postgres -d market_intelligence -f migrations/005_texto_completo.sql
-- DEPOIS: migrations/005_texto_completo_teste.sql
-- ROLLBACK: migrations/005_texto_completo_rollback.sql
-- =============================================================================

BEGIN;

CREATE TABLE IF NOT EXISTS mi.artigos_texto (
    artigo_id         UUID         NOT NULL,
    status            VARCHAR(10)  NOT NULL,
    motivo            VARCHAR(120),
    url_real          TEXT,
    dominio           VARCHAR(255),
    texto             TEXT,
    tamanho           INTEGER      NOT NULL DEFAULT 0,
    tentativas        SMALLINT     NOT NULL DEFAULT 1,
    ultima_tentativa  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    obtido_em         TIMESTAMPTZ,
    updated_at        TIMESTAMPTZ  NOT NULL DEFAULT NOW(),

    CONSTRAINT artigos_texto_pkey      PRIMARY KEY (artigo_id),
    CONSTRAINT artigos_texto_artigo_fk FOREIGN KEY (artigo_id)
        REFERENCES mi.artigos(id) ON DELETE CASCADE,
    CONSTRAINT artigos_texto_status_ck CHECK (status IN ('ok', 'paywall', 'erro'))
);

CREATE INDEX IF NOT EXISTS idx_artigos_texto_status  ON mi.artigos_texto(status);
CREATE INDEX IF NOT EXISTS idx_artigos_texto_dominio ON mi.artigos_texto(dominio);

DROP TRIGGER IF EXISTS trg_artigos_texto_updated_at ON mi.artigos_texto;
CREATE TRIGGER trg_artigos_texto_updated_at
    BEFORE UPDATE ON mi.artigos_texto
    FOR EACH ROW EXECUTE FUNCTION mi.set_updated_at();

COMMENT ON TABLE  mi.artigos_texto        IS
    'Texto completo da materia (corpo, sem menu/propaganda) e o resultado de cada tentativa de baixa. Sem linha = ainda nao tentado';
COMMENT ON COLUMN mi.artigos_texto.status IS
    'ok = texto obtido; paywall = materia fechada/acesso negado (nao se tenta de novo); erro = falha, tentada de novo ate o maximo de tentativas';

CREATE TABLE IF NOT EXISTS mi.artigos_trechos (
    id         UUID          NOT NULL DEFAULT uuid_generate_v4(),
    artigo_id  UUID          NOT NULL,
    ordem      SMALLINT      NOT NULL,
    texto      TEXT          NOT NULL,
    embedding  VECTOR(384)   NOT NULL,
    modelo     VARCHAR(60)   NOT NULL,
    gerado_em  TIMESTAMPTZ   NOT NULL DEFAULT NOW(),

    CONSTRAINT artigos_trechos_pkey      PRIMARY KEY (id),
    CONSTRAINT artigos_trechos_ordem_uk  UNIQUE (artigo_id, ordem),
    CONSTRAINT artigos_trechos_artigo_fk FOREIGN KEY (artigo_id)
        REFERENCES mi.artigos(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_artigos_trechos_hnsw
    ON mi.artigos_trechos
    USING hnsw (embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);

COMMENT ON TABLE mi.artigos_trechos IS
    'Trechos de ~1000 caracteres do texto completo, cada um com vetor multilingual-e5-small, para a busca do chat';

ALTER TABLE mi.artigos_processados ADD COLUMN IF NOT EXISTS com_texto BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE mi.embeddings          ADD COLUMN IF NOT EXISTS com_texto BOOLEAN NOT NULL DEFAULT FALSE;

COMMENT ON COLUMN mi.artigos_processados.com_texto IS
    'TRUE = classificacao e resumo feitos com o texto completo da materia';
COMMENT ON COLUMN mi.embeddings.com_texto IS
    'TRUE = vetor gerado com o resumo feito a partir do texto completo';

GRANT SELECT, INSERT, UPDATE, DELETE ON mi.artigos_texto, mi.artigos_trechos TO mi_app;

COMMIT;
