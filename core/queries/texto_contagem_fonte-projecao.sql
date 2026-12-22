SELECT f.slug AS fonte_slug,
       f.nome AS fonte_nome,
       COUNT(*) AS total,
       COUNT(*) FILTER (WHERE t.status = 'ok') AS com_texto,
       COUNT(*) FILTER (WHERE t.status = 'paywall') AS paywall,
       COUNT(*) FILTER (WHERE t.status = 'erro'
                          AND t.tentativas >= %(max_tentativas)s) AS erro,
       COUNT(*) FILTER (WHERE t.artigo_id IS NULL
                           OR (t.status = 'erro'
                               AND t.tentativas < %(max_tentativas)s)) AS pendente
FROM mi.artigos a
JOIN mi.fontes f ON f.id = a.fonte_id
LEFT JOIN mi.artigos_texto t ON t.artigo_id = a.id
