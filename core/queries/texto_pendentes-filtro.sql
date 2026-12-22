WHERE (t.artigo_id IS NULL
       OR (t.status = 'erro'
           AND t.tentativas < %(max_tentativas)s
           AND t.ultima_tentativa < NOW() - (%(horas_retentativa)s || ' hours')::INTERVAL))
  AND (p.artigo_id IS NULL OR p.relevancia_score >= %(score_min)s)
ORDER BY (t.artigo_id IS NOT NULL), a.data_publicacao DESC NULLS LAST, a.coletado_em DESC
LIMIT %(limite)s
