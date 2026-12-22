"""
DAG: nexus.marketintelligence.backfill_texto
Descricao: Recupera o texto completo do HISTORICO de artigos (MKI-32), em lotes, e propaga:
  contagem inicial -> baixar textos -> reclassificar/resumir com o texto -> embeddings do
  artigo -> trechos vetorizados -> contagem final.
Disparo: SOMENTE manual (schedule=None). Seguro para rodar de novo: so pega o que falta, nunca
         repete paywall nem passa do maximo de tentativas (MI_TEXTO_MAX_TENTATIVAS, 3).
Parametros (Trigger DAG w/ config): lote (artigos por lote, 100), limite (maximo de artigos
  a baixar na execucao, 0 = todos), score_min (so artigos ja classificados com score >= N, 4;
  0 = todos), tempo_max_min (para de baixar apos N minutos, 240), reproc_limite (artigos a
  reclassificar, 0 = todos que ganharam texto), trechos_limite (idem para os trechos).
Compativel com Python 3.8+
"""

import os
import sys
from datetime import datetime, timedelta
from typing import Any, Dict

from airflow import DAG
from airflow.models.param import Param
from airflow.operators.python import PythonOperator
from dotenv import load_dotenv

MI_ROOT = os.environ.get("MI_PROJECT_ROOT", "/home/mano/projetos/datasul/marketIntelligence")
sys.path.insert(0, MI_ROOT)
load_dotenv(os.path.join(MI_ROOT, ".env"))

DEFAULT_ARGS = {
    "owner": "antonio.mano",
    "depends_on_past": False,
    "retries": 0,  # o backfill e re-executavel; nao repetir sozinho e bater de novo nos sites
    "email_on_failure": True,
    "email": [os.getenv("SMTP_FROM", "ti@lorenzetti.com.br")],
}


def _p(context: Dict[str, Any], nome: str) -> int:
    return int(context["params"][nome])


def task_baixar(**context) -> Dict[str, Any]:
    from core.tarefas_texto import backfill_baixar
    return backfill_baixar(lote=_p(context, "lote"), limite=_p(context, "limite"),
                           score_min=_p(context, "score_min"),
                           tempo_max_min=_p(context, "tempo_max_min"))


def task_reprocessar(**context) -> Dict[str, Any]:
    from core.reprocessamento import reprocessar_com_texto
    return {"reprocessados": reprocessar_com_texto(limite=_p(context, "reproc_limite"),
                                                   score_min=max(_p(context, "score_min"), 0))}


def task_embeddings(**context) -> Dict[str, Any]:
    from core.pipeline_embeddings import gerar_embeddings_pendentes
    return {"embeddings": gerar_embeddings_pendentes(limite=_p(context, "reproc_limite"))}


def task_trechos(**context) -> Dict[str, Any]:
    from core.pipeline_trechos import gerar_trechos_pendentes
    return {"artigos_com_trechos": gerar_trechos_pendentes(limite=_p(context, "trechos_limite"))}


with DAG(
    dag_id="nexus.marketintelligence.backfill_texto",
    description="Market Intelligence -- Recuperacao do texto completo do historico (MKI-32)",
    schedule=None,
    start_date=datetime(2026, 12, 22),
    catchup=False,
    max_active_runs=1,
    default_args=DEFAULT_ARGS,
    params={
        "lote": Param(100, type="integer", minimum=1),
        "limite": Param(0, type="integer", minimum=0),
        "score_min": Param(4, type="integer", minimum=0),
        "tempo_max_min": Param(240, type="integer", minimum=0),
        "reproc_limite": Param(0, type="integer", minimum=0),
        "trechos_limite": Param(0, type="integer", minimum=0),
    },
    tags=["market-intelligence", "texto", "backfill"],
) as dag:

    t_baixar = PythonOperator(task_id="baixar_textos", python_callable=task_baixar,
                              execution_timeout=timedelta(hours=8))
    t_reprocessar = PythonOperator(task_id="reprocessar_com_texto", python_callable=task_reprocessar)
    t_embeddings = PythonOperator(task_id="gerar_embeddings", python_callable=task_embeddings)
    t_trechos = PythonOperator(task_id="gerar_trechos", python_callable=task_trechos)

    t_baixar >> t_reprocessar >> t_embeddings >> t_trechos
