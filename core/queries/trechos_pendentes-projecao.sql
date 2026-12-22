SELECT a.id, a.titulo, t.texto AS texto_completo
FROM mi.artigos_texto t
JOIN mi.artigos a ON a.id = t.artigo_id
JOIN mi.artigos_processados p ON p.artigo_id = a.id
