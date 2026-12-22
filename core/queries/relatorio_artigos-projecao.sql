SELECT a.id, a.titulo, a.url, p.resumo_pt,
       f.nome AS fonte_nome, a.data_publicacao,
       LEFT(t.texto, %(max_chars_texto)s) AS texto_inicio
FROM mi.artigos_processados p
JOIN mi.artigos a ON a.id = p.artigo_id
JOIN mi.fontes  f ON f.id = a.fonte_id
LEFT JOIN mi.artigos_texto t ON t.artigo_id = a.id AND t.status = 'ok'
