INSERT INTO mi.artigos_processados
    (artigo_id, resumo_pt, categoria, relevancia_score,
     tom, entidades, modelo_ia, com_texto)
VALUES (%s, %s, %s::mi.categoria_artigo, %s,
        %s::mi.tom_artigo, %s::jsonb, %s, %s)
