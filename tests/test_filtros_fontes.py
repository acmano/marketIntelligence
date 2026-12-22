from scrapers import filtros_fontes as f


def test_sem_filtro_passa_tudo():
    assert f.passa_filtro(None, "Qualquer coisa")
    assert f.passa_filtro((), "Qualquer coisa")
    assert f.termos_da_fonte("abal") is None


def test_ignora_acento_e_caixa():
    termos = f.termos_da_fonte("agencia-brasil-economia")
    assert f.passa_filtro(termos, "Preço do ALUMÍNIO sobe na bolsa")
    assert f.passa_filtro(termos, "Dólar fecha em alta")


def test_procura_tambem_no_resumo_sem_html():
    termos = f.termos_da_fonte("infomoney-mercados")
    assert f.passa_filtro(termos, "Mercado hoje", "<p>Queda do <b>cobre</b> em Londres</p>")


def test_materia_fora_do_assunto_e_barrada():
    termos = f.termos_da_fonte("infomoney-mercados")
    assert not f.passa_filtro(termos, "Vingadores bate recorde de bilheteria", "Filme estreia")


def test_controle_positivo_das_duas_fontes_filtradas():
    assert set(f.FILTROS) == {"agencia-brasil-economia", "infomoney-mercados"}
    for termos in f.FILTROS.values():
        assert "cobre" in termos and "aluminio" in termos
