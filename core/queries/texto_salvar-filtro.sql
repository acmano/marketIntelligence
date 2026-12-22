ON CONFLICT (artigo_id) DO UPDATE SET
    status           = EXCLUDED.status,
    motivo           = EXCLUDED.motivo,
    url_real         = COALESCE(EXCLUDED.url_real, mi.artigos_texto.url_real),
    dominio          = COALESCE(EXCLUDED.dominio, mi.artigos_texto.dominio),
    texto            = EXCLUDED.texto,
    tamanho          = EXCLUDED.tamanho,
    tentativas       = mi.artigos_texto.tentativas + 1,
    ultima_tentativa = NOW(),
    obtido_em        = EXCLUDED.obtido_em
