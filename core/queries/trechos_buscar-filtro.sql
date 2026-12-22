WHERE p.relevancia_score >= %(score_min)s
  AND a.data_publicacao >= NOW() - (%(dias)s || ' days')::INTERVAL
  AND (%(categoria)s::text IS NULL OR p.categoria::text = %(categoria)s::text)
ORDER BY x.embedding <=> %(vetor)s::vector
LIMIT %(limite)s
