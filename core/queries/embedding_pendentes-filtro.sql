WHERE p.relevancia_score >= %s
  AND (e.id IS NULL OR (p.com_texto = TRUE AND e.com_texto = FALSE))
ORDER BY p.relevancia_score DESC
LIMIT %s
