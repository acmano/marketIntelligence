SELECT a.id AS artigo_id, a.titulo, a.url, p.resumo_pt, p.categoria,
       p.relevancia_score AS relevancia, p.tom, f.nome AS fonte_nome,
       a.data_publicacao, x.ordem AS trecho_ordem, x.texto AS trecho,
       1.0 - (x.embedding <=> %(vetor)s::vector) AS similaridade
FROM mi.artigos_trechos x
JOIN mi.artigos a ON a.id = x.artigo_id
JOIN mi.artigos_processados p ON p.artigo_id = a.id
JOIN mi.fontes f ON f.id = a.fonte_id
