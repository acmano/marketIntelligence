SELECT a.id, a.titulo, p.resumo_pt, p.relevancia_score, p.com_texto
FROM mi.artigos_processados p
JOIN mi.artigos a ON a.id = p.artigo_id
LEFT JOIN mi.embeddings e ON e.artigo_id = a.id
