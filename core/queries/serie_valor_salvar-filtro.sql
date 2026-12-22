ON CONFLICT (serie_id, data) DO UPDATE
SET valor = EXCLUDED.valor, coletado_em = NOW()
WHERE mi.serie_valor.valor IS DISTINCT FROM EXCLUDED.valor::numeric(18,6)
