SELECT a.id, a.url, a.titulo, f.slug AS fonte_slug,
       COALESCE(t.tentativas, 0) AS tentativas
FROM mi.artigos a
JOIN mi.fontes f ON f.id = a.fonte_id
LEFT JOIN mi.artigos_texto t ON t.artigo_id = a.id
LEFT JOIN mi.artigos_processados p ON p.artigo_id = a.id
