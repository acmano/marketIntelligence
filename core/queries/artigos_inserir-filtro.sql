WHERE NOT EXISTS (
    SELECT 1
    FROM   mi.artigos a
    LEFT   JOIN mi.artigos_texto t ON t.artigo_id = a.id
    WHERE  a.fonte_id = %(fonte_id)s::uuid
      AND  %(url)s::text NOT LIKE 'https://news.google.com/%%'
      AND  a.url LIKE 'https://news.google.com/%%'
      AND  (t.url_real = %(url)s::text
            OR (lower(regexp_replace(a.titulo, ' - [^-]+$', '')) = lower(%(titulo)s::text)
                AND (%(data_publicacao)s::timestamptz IS NULL OR a.data_publicacao IS NULL
                     OR abs(extract(epoch FROM a.data_publicacao - %(data_publicacao)s::timestamptz)) < 7 * 86400)))
)
ON CONFLICT (url) DO NOTHING
