from core import chunker


def test_texto_vazio_e_curto():
    assert chunker.dividir_trechos("") == []
    assert chunker.dividir_trechos("  ") == []
    assert chunker.dividir_trechos("Um paragrafo curto.") == ["Um paragrafo curto."]


def test_divide_em_trechos_de_ate_o_alvo_com_sobreposicao():
    paragrafos = ["Paragrafo %d. " % i + "palavra " * 60 for i in range(10)]
    trechos = chunker.dividir_trechos("\n\n".join(paragrafos))
    assert len(trechos) > 1
    assert all(len(t) <= chunker.ALVO + chunker.SOBREPOSICAO + 10 for t in trechos)
    ultima_palavra_do_primeiro = trechos[0].split()[-3:]
    assert " ".join(ultima_palavra_do_primeiro) in trechos[1]


def test_paragrafo_gigante_vira_frases_sem_cortar_palavra():
    texto = " ".join("Frase numero %d termina aqui." % i for i in range(200))
    trechos = chunker.dividir_trechos(texto)
    assert len(trechos) > 1
    assert all(t.endswith(".") for t in trechos)


def test_palavra_gigante_e_cortada():
    trechos = chunker.dividir_trechos("x" * 3500)
    assert len(trechos) >= 3 and all(len(t) <= chunker.ALVO + chunker.SOBREPOSICAO for t in trechos)


def test_maximo_de_trechos():
    texto = "\n\n".join("Paragrafo %d " % i + "a " * 400 for i in range(100))
    assert len(chunker.dividir_trechos(texto)) == chunker.MAX_TRECHOS
