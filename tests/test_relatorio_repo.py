from datetime import datetime

from core import relatorio_repo as rr
from tests.fakes import Banco


def test_busca_artigos_da_semana_com_inicio_do_texto(monkeypatch):
    b = Banco([(["id", "titulo", "resumo_pt", "texto_inicio"], [(1, "T", "R", "inicio do texto")])])
    monkeypatch.setattr(rr, "get_conn", b.get_conn)
    ini, fim = datetime(2026, 12, 14), datetime(2026, 12, 21)
    r = rr.buscar_artigos_semana("economia", ini, fim, score_min=6, limite=3)
    assert r[0]["texto_inicio"] == "inicio do texto"
    sql, p = b.execucoes[0]
    assert "LEFT JOIN mi.artigos_texto" in sql and "LEFT(t.texto" in sql
    assert p == {"categoria": "economia", "inicio": ini, "fim": fim, "score_min": 6, "limite": 3,
                 "max_chars_texto": rr.MAX_CHARS_TEXTO}
