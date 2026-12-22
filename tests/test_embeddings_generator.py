import os

import pytest

from embeddings import generator as g


@pytest.fixture
def espiao(monkeypatch):
    vistos = []

    def falso(textos):
        vistos.append(list(textos))
        return [[0.0] * g.DIMENSOES for _ in textos]

    monkeypatch.setattr(g, "_vetorizar", falso)
    return vistos


def test_constantes_do_modelo():
    assert g.DIMENSOES == 384
    assert g.NOME_MODELO == "multilingual-e5-small"
    assert g.REPO_PADRAO == "Xenova/multilingual-e5-small"


def test_pergunta_usa_prefixo_query(espiao):
    v = g.gerar_embedding_consulta("  preço do PP?  ")
    assert len(v) == 384
    assert espiao[0] == ["query: preço do PP?"]


def test_artigo_usa_prefixo_passage_com_titulo_e_resumo(espiao):
    g.gerar_embedding_artigo("Titulo", "Resumo")
    assert espiao[0] == ["passage: Titulo\n\nResumo"]


def test_embeddings_em_lotes(espiao):
    out = g.gerar_embeddings(["a"] * 5, "passage", lote=2)
    assert len(out) == 5
    assert [len(x) for x in espiao] == [2, 2, 1]


def test_tipo_invalido():
    with pytest.raises(ValueError):
        g.gerar_embeddings(["a"], "outro")


def test_pergunta_vazia():
    with pytest.raises(ValueError):
        g.gerar_embedding_consulta("   ")


def test_artigo_sem_titulo_e_resumo():
    with pytest.raises(ValueError):
        g.gerar_embedding_artigo("", "")


def test_texto_artigo_so_titulo():
    assert g.texto_artigo("T", None) == "T"


def test_pasta_modelo_sem_download_quando_arquivos_existem(monkeypatch, tmp_path):
    pasta = tmp_path / "Xenova" / "multilingual-e5-small"
    for arq in g.ARQUIVOS:
        (pasta / arq).parent.mkdir(parents=True, exist_ok=True)
        (pasta / arq).write_bytes(b"x")
    monkeypatch.setenv("MI_EMBEDDING_CACHE_DIR", str(tmp_path))
    assert g._pasta_modelo() == str(pasta)


def test_pasta_modelo_baixa_o_que_falta(monkeypatch, tmp_path):
    import types
    import sys
    baixados = []
    falso = types.ModuleType("huggingface_hub")
    falso.hf_hub_download = lambda **kw: baixados.append(kw["filename"])
    monkeypatch.setitem(sys.modules, "huggingface_hub", falso)
    monkeypatch.setenv("MI_EMBEDDING_CACHE_DIR", str(tmp_path))
    g._pasta_modelo()
    assert sorted(baixados) == sorted(g.ARQUIVOS)


# --- modelo real (só roda se onnxruntime e os arquivos do modelo existirem) -------------
def _modelo_real_disponivel():
    base = os.getenv("MI_EMBEDDING_CACHE_DIR", "")
    try:
        import onnxruntime, tokenizers  # noqa: F401
    except ImportError:
        return False
    return os.path.exists(os.path.join(base, "Xenova", "multilingual-e5-small", g.ARQUIVO_MODELO))


@pytest.mark.skipif(not _modelo_real_disponivel(), reason="modelo local não disponível")
def test_modelo_real_gera_384_dimensoes_normalizadas_e_semantica():
    q = g.gerar_embedding_consulta("preço do polipropileno em alta")
    perto = g.gerar_embedding_artigo("Polipropileno sobe", "Preço da resina PP subiu 5% na semana")
    longe = g.gerar_embedding_artigo("Final da copa", "Brasil joga amanhã")
    assert len(q) == 384
    assert abs(sum(x * x for x in q) - 1.0) < 1e-3
    dot = lambda a, b: sum(x * y for x, y in zip(a, b))  # noqa: E731
    assert dot(q, perto) > dot(q, longe)
