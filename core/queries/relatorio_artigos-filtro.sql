WHERE p.categoria = %(categoria)s::mi.categoria_artigo
  AND p.relevancia_score >= %(score_min)s
  AND a.coletado_em >= %(inicio)s
  AND a.coletado_em <  %(fim)s
ORDER BY p.relevancia_score DESC, a.data_publicacao DESC
LIMIT %(limite)s
