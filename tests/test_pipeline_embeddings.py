import sys
import types

import pytest

from core import pipeline_embeddings as pe


@pytest.fixture
def ambiente(monkeypatch):
    """Banco falso com N artigos pendentes; gerador falso; registra o que foi salvo."""
    estado = {"pendentes": [], "salvos": [], "pedidos": [], "com_texto": []}

    def buscar(score_min=4, limite=200):
        estado["pedidos"].append(limite)
        return estado["pendentes"][:limite]

    def salvar(artigo_id, vetor, modelo, com_texto=False):
        estado["salvos"].append((artigo_id, len(vetor), modelo))
        estado["com_texto"].append(com_texto)
        estado["pendentes"] = [a for a in estado["pendentes"] if str(a["id"]) != artigo_id]
        return True

    repo = types.ModuleType("core.embeddings_repo")
    repo.buscar_artigos_nao_vetorizados = buscar
    repo.salvar_embedding = salvar
    monkeypatch.setitem(sys.modules, "core.embeddings_repo", repo)
    import embeddings.generator as gen
    monkeypatch.setattr(gen, "gerar_embeddings",
                        lambda textos, tipo="passage", lote=16: [[0.1] * 384 for _ in textos])
    monkeypatch.delenv("MI_EMBEDDING_LIMITE_EXEC", raising=False)
    monkeypatch.delenv("MI_EMBEDDING_LOTE", raising=False)
    return estado


def _artigos(n):
    return [{"id": i, "titulo": "T%d" % i, "resumo_pt": "R%d" % i} for i in range(n)]


def test_sem_pendentes_retorna_zero(ambiente):
    assert pe.gerar_embeddings_pendentes() == 0


def test_limite_padrao_300_em_lotes_de_100(ambiente):
    ambiente["pendentes"] = _artigos(450)
    assert pe.gerar_embeddings_pendentes() == 300
    assert ambiente["pedidos"] == [100, 100, 100]
    assert all(m == "multilingual-e5-small" and d == 384 for _, d, m in ambiente["salvos"])
    assert len(ambiente["pendentes"]) == 150


def test_repassa_se_o_resumo_veio_do_texto_completo(ambiente):
    ambiente["pendentes"] = [{"id": 1, "titulo": "T", "resumo_pt": "R", "com_texto": True},
                             {"id": 2, "titulo": "T", "resumo_pt": "R", "com_texto": False}]
    assert pe.gerar_embeddings_pendentes(limite=0) == 2
    assert ambiente["com_texto"] == [True, False]


def test_limite_zero_reprocessa_tudo_depois_da_migracao(ambiente):
    ambiente["pendentes"] = _artigos(450)
    assert pe.gerar_embeddings_pendentes(limite=0) == 450
    assert ambiente["pendentes"] == []


def test_limite_vem_do_ambiente(ambiente, monkeypatch):
    monkeypatch.setenv("MI_EMBEDDING_LIMITE_EXEC", "0")
    monkeypatch.setenv("MI_EMBEDDING_LOTE", "50")
    ambiente["pendentes"] = _artigos(120)
    assert pe.gerar_embeddings_pendentes() == 120
    assert ambiente["pedidos"][0] == 50


def test_resumo_ausente_usa_titulo(ambiente, monkeypatch):
    textos = []
    import embeddings.generator as gen
    monkeypatch.setattr(gen, "gerar_embeddings",
                        lambda t, tipo="passage", lote=16: textos.extend(t) or [[0.0] * 384 for _ in t])
    ambiente["pendentes"] = [{"id": 1, "titulo": "Só título", "resumo_pt": None}]
    assert pe.gerar_embeddings_pendentes() == 1
    assert textos == ["Só título\n\nSó título"]


def test_falha_do_gerador_nao_gera_laco_infinito(ambiente, monkeypatch):
    import embeddings.generator as gen

    def quebra(*a, **k):
        raise RuntimeError("modelo indisponível")

    monkeypatch.setattr(gen, "gerar_embeddings", quebra)
    ambiente["pendentes"] = _artigos(5)
    assert pe.gerar_embeddings_pendentes(limite=0) == 0
    assert len(ambiente["pedidos"]) == 1


def test_falha_ao_salvar_nao_gera_laco_infinito(ambiente, monkeypatch):
    repo = sys.modules["core.embeddings_repo"]
    repo.salvar_embedding = lambda *a: False
    ambiente["pendentes"] = _artigos(5)
    assert pe.gerar_embeddings_pendentes(limite=0) == 0
    assert len(ambiente["pedidos"]) == 1
