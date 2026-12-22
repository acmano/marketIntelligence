SELECT a.id, a.titulo, a.url, a.data_publicacao, t.texto AS texto_completo,
       f.nome AS fonte_nome, f.slug AS fonte_slug
FROM mi.artigos_texto t
JOIN mi.artigos a ON a.id = t.artigo_id
JOIN mi.fontes f ON f.id = a.fonte_id
JOIN mi.artigos_processados p ON p.artigo_id = a.id
