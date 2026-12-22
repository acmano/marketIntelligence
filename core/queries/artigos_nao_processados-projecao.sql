SELECT a.id, a.titulo, a.url, a.texto_bruto, a.data_publicacao,
       f.nome AS fonte_nome, f.slug AS fonte_slug,
       t.texto AS texto_completo
FROM mi.artigos a
JOIN mi.fontes f ON f.id = a.fonte_id
LEFT JOIN mi.artigos_texto t ON t.artigo_id = a.id AND t.status = 'ok'
