INSERT INTO mi.artigos (fonte_id, titulo, url, texto_bruto, data_publicacao)
SELECT %(fonte_id)s::uuid, %(titulo)s::text, %(url)s::text, %(texto_bruto)s::text,
       %(data_publicacao)s::timestamptz
