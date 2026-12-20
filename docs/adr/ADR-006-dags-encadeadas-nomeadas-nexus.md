# ADR-006: DAGs encadeadas por gatilho, nomeadas `nexus.marketintelligence.*`

Estado: aceita (refatoração de dezembro de 2026).

## Decisão
Só a coleta tem agenda (06h BRT). Ela dispara o processamento ao terminar; o processamento dispara o relatório. Os `dag_id` seguem o padrão do Airflow do Nexus (`nexus.marketintelligence.coleta|processamento|powerpoint`). As DAGs são publicadas em `/opt/airflow-prod/dags/nexus/marketintelligence/` (publicação versionada, PTF-400).

## Consequências
- Um único horário a vigiar; se a coleta não roda, nada roda depois.
- Pausar o processamento (como em 19/12) não impede a coleta: os artigos se acumulam sem resumo.
- Os nomes antigos (`mi_coleta`, `mi_processamento`) deixaram de existir; o `execucoes_log` tem linhas dos dois nomes.
- O gatilho do relatório não filtra a segunda-feira no código atual; conferir no Airflow.
