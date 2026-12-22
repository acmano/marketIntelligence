"""Verifica (sem Airflow instalado) o encadeamento e os parametros das DAGs alteradas."""
import ast
import os

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _fonte(nome):
    with open(os.path.join(RAIZ, "dags", nome), encoding="utf-8") as f:
        return f.read()


def test_todas_as_dags_compilam():
    for nome in os.listdir(os.path.join(RAIZ, "dags")):
        if nome.endswith(".py"):
            ast.parse(_fonte(nome))


def test_coleta_baixa_textos_antes_de_disparar_o_processamento():
    s = _fonte("mi_coleta.py")
    assert "carregar_fontes >> coletas >> baixar_textos >> trigger_processamento" in s
    assert 'task_id="baixar_textos"' in s


def test_processamento_reprocessa_e_gera_trechos():
    s = _fonte("mi_processamento.py")
    assert "t_classificar >> t_reprocessar >> t_embeddings >> t_trechos >> trigger_powerpoint" in s
    assert "reprocessar_com_texto" in s and "gerar_trechos_pendentes" in s


def test_backfill_e_manual_sem_retentativa_e_com_parametros():
    s = _fonte("mi_backfill_texto.py")
    assert "schedule=None" in s and '"retries": 0' in s
    for p in ("lote", "limite", "score_min", "tempo_max_min", "reproc_limite", "trechos_limite"):
        assert '"%s": Param(' % p in s
    assert "t_baixar >> t_reprocessar >> t_embeddings >> t_trechos" in s
    assert "nexus.marketintelligence.backfill_texto" in s


def test_powerpoint_usa_o_repositorio_com_texto_completo():
    s = _fonte("mi_powerpoint.py")
    assert "buscar_artigos_semana" in s and "SELECT" not in s.split("def _gerar_conteudo")[0]
