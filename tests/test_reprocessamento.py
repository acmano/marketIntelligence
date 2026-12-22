import pytest

from core import reprocessamento as rp
from tests.fakes import Banco


@pytest.fixture
def banco(monkeypatch):
    b = Banco()
    monkeypatch.setattr(rp, "get_conn", b.get_conn)
    return b


def test_buscar_so_texto_ok_ainda_nao_reprocessado(banco):
    banco.respostas = [(["id", "titulo", "texto_completo"], [(1, "T", "corpo")])]
    assert rp.buscar_para_reprocessar(limite=5, score_min=4)[0]["texto_completo"] == "corpo"
    sql, p = banco.execucoes[0]
    assert "t.status = 'ok'" in sql and "p.com_texto = FALSE" in sql
    assert p == {"limite": 5, "score_min": 4}


def test_limite_zero_vira_sem_limite(banco):
    banco.respostas = [(["id"], [])]
    rp.buscar_para_reprocessar(limite=0)
    assert banco.execucoes[0][1]["limite"] is None


def test_reprocessa_e_salva(monkeypatch):
    monkeypatch.setattr(rp, "buscar_para_reprocessar", lambda limite, score_min: [{"id": 1}, {"id": 2}])
    monkeypatch.setattr(rp, "processar_lote", lambda artigos: [{"artigo_id": a["id"]} for a in artigos])
    monkeypatch.setattr(rp, "salvar_lote", lambda res: len(res))
    assert rp.reprocessar_com_texto(limite=10, score_min=4) == 2


def test_sem_pendentes_nao_chama_ia(monkeypatch):
    monkeypatch.setattr(rp, "buscar_para_reprocessar", lambda limite, score_min: [])
    monkeypatch.setattr(rp, "processar_lote", lambda a: pytest.fail("nao deveria chamar a IA"))
    assert rp.reprocessar_com_texto() == 0


def test_limites_padrao_do_ambiente(monkeypatch):
    vistos = {}
    monkeypatch.setenv("MI_REPROC_LIMITE_EXEC", "7")
    monkeypatch.setenv("MI_SCORE_MIN_EMBEDDING", "5")
    monkeypatch.setattr(rp, "buscar_para_reprocessar", lambda limite, score_min: vistos.update(l=limite, s=score_min) or [])
    rp.reprocessar_com_texto()
    assert vistos == {"l": 7, "s": 5}
