ON CONFLICT (artigo_id) DO UPDATE SET
    embedding = EXCLUDED.embedding,
    modelo    = EXCLUDED.modelo,
    com_texto = EXCLUDED.com_texto,
    gerado_em = NOW()
