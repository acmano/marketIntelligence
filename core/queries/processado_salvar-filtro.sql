ON CONFLICT (artigo_id) DO UPDATE SET
    resumo_pt        = EXCLUDED.resumo_pt,
    categoria        = EXCLUDED.categoria,
    relevancia_score = EXCLUDED.relevancia_score,
    tom              = EXCLUDED.tom,
    entidades        = EXCLUDED.entidades,
    modelo_ia        = EXCLUDED.modelo_ia,
    com_texto        = EXCLUDED.com_texto,
    updated_at       = NOW()
