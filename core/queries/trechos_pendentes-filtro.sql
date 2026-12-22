WHERE t.status = 'ok'
  AND p.relevancia_score >= %s
  AND NOT EXISTS (SELECT 1 FROM mi.artigos_trechos x WHERE x.artigo_id = a.id)
ORDER BY p.relevancia_score DESC, a.data_publicacao DESC NULLS LAST
LIMIT %s
