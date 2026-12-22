INSERT INTO mi.artigos_texto
    (artigo_id, status, motivo, url_real, dominio, texto, tamanho,
     tentativas, ultima_tentativa, obtido_em)
VALUES (%(artigo_id)s, %(status)s, %(motivo)s, %(url_real)s, %(dominio)s, %(texto)s,
        %(tamanho)s, 1, NOW(), CASE WHEN %(status)s = 'ok' THEN NOW() END)
