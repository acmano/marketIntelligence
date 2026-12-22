from core import tarefas_texto as tt


def test_coleta_usa_limite_do_ambiente_e_registra_contagem(monkeypatch):
    chamadas = {}
    monkeypatch.setenv("MI_TEXTO_LIMITE_COLETA", "42")
    monkeypatch.setattr(tt.texto_pipeline, "baixar_textos_pendentes",
                        lambda limite, lote: chamadas.setdefault("limite", limite) and {"ok": 1, "paywall": 0, "erro": 0, "tentados": 1})
    monkeypatch.setattr(tt.texto_pipeline, "registrar_contagem", lambda *a: chamadas.setdefault("contou", True))
    r = tt.baixar_textos_da_coleta()
    assert chamadas == {"limite": 42, "contou": True} and r["erro_geral"] is None and r["ok"] == 1


def test_coleta_nunca_levanta(monkeypatch):
    def quebra(**k):
        raise RuntimeError("rede fora")

    monkeypatch.setattr(tt.texto_pipeline, "baixar_textos_pendentes", quebra)
    r = tt.baixar_textos_da_coleta(limite=5)
    assert r["tentados"] == 0 and "rede fora" in r["erro_geral"]


def test_inteiro_invalido_usa_padrao(monkeypatch):
    monkeypatch.setenv("MI_TEXTO_LIMITE_COLETA", "x")
    assert tt._inteiro("MI_TEXTO_LIMITE_COLETA", 400) == 400


def test_backfill_converte_minutos_e_conta_antes_e_depois(monkeypatch):
    ev = []
    monkeypatch.setattr(tt.texto_pipeline, "registrar_contagem", lambda t="": ev.append(t))
    monkeypatch.setattr(tt.texto_pipeline, "baixar_textos_pendentes",
                        lambda **k: ev.append(k) or {"tentados": 3})
    assert tt.backfill_baixar(lote=50, limite=0, score_min=4, tempo_max_min=2) == {"tentados": 3}
    assert ev[0] == "Antes do backfill" and ev[2] == "Depois do backfill"
    assert ev[1] == {"limite": 0, "lote": 50, "score_min": 4, "tempo_max_s": 120}
