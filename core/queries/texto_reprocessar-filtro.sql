WHERE t.status = 'ok'
  AND p.com_texto = FALSE
  AND p.relevancia_score >= %(score_min)s
ORDER BY p.relevancia_score DESC, a.data_publicacao DESC NULLS LAST
LIMIT %(limite)s
