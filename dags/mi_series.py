"""
DAGs: nexus.marketintelligence.series_diarias e nexus.marketintelligence.series_mensais
Descricao: Coleta das series numericas de preco e indice (MKI-34) usadas pelo chat.
  diarias: dias uteis as 12h15 UTC (dolar PTAX do BCB)
  mensais: dias 5, 10 e 15 (Pink Sheet, FRED, BCB e Comex Stat publicam em datas diferentes;
           a gravacao e idempotente e absorve revisoes)

Compativel com Python 3.8+
"""

import os
import sys
from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.python import PythonOperator
from dotenv import load_dotenv

MI_ROOT = os.environ.get("MI_PROJECT_ROOT", "/home/mano/projetos/datasul/marketIntelligence")
sys.path.insert(0, MI_ROOT)
load_dotenv(os.path.join(MI_ROOT, ".env"))

DEFAULT_ARGS = {
    "owner": "antonio.mano",
    "depends_on_past": False,
    "retries": 3,
    "retry_delay": timedelta(minutes=10),
    "retry_exponential_backoff": True,
    "email_on_failure": True,
    "email": [os.getenv("SMTP_FROM", "ti@lorenzetti.com.br")],
}

AGENDAS = (
    ("series_diarias", "D", "15 12 * * 1-5"),
    ("series_mensais", "M", "30 12 5,10,15 * *"),
)


def tarefa_coletar(frequencia, **context):
    from core.series_coleta import coletar_series
    return coletar_series(frequencia)


def criar_dag(nome, frequencia, agenda):
    with DAG(
        dag_id="nexus.marketintelligence." + nome,
        description="Market Intelligence -- series de preco e indice",
        schedule=agenda,
        start_date=datetime(2026, 12, 1),
        catchup=False,
        max_active_runs=1,
        default_args=DEFAULT_ARGS,
        tags=["market-intelligence", "series"],
    ) as dag:
        PythonOperator(task_id="coletar_series", python_callable=tarefa_coletar,
                       op_kwargs={"frequencia": frequencia})
    return dag


for _nome, _frequencia, _agenda in AGENDAS:
    globals()["dag_" + _nome] = criar_dag(_nome, _frequencia, _agenda)
