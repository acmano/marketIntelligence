# Registro de decisões de arquitetura (ADR)

| ADR | Decisão | Estado |
|---|---|---|
| [001](ADR-001-pgvector-no-postgresql-compartilhado.md) | pgvector no PostgreSQL já existente | Aceita; **risco aberto** (incidente de 19/12) |
| [002](ADR-002-claude-api-e-cadeia-de-provedores.md) | API Claude para análise; cadeia de provedores em revisão | Aceita; extensão em revisão |
| [003](ADR-003-dois-espacos-de-vetores.md) | Dois espaços de vetores: OpenAI 1536 no pipeline, modelo local 384 no chat do Nexus | Aceita |
| [004](ADR-004-streamlit-mvp-para-programas-nexus.md) | Streamlit no MVP, programas `NXIM*` no Nexus | Aceita; transição em curso |
| [005](ADR-005-coleta-por-rss-cadastrado-no-banco.md) | Coleta por RSS genérico, fontes cadastradas no banco | Aceita |
| [006](ADR-006-dags-encadeadas-nomeadas-nexus.md) | DAGs encadeadas por gatilho, nomeadas `nexus.marketintelligence.*` | Aceita |
| [007](ADR-007-relatorios-como-arquivos.md) | Relatórios semanais como arquivos, sem registro em banco | Aceita; pendência de produto |

Formato: contexto, decisão, consequências. Para uma nova decisão, copie o arquivo mais próximo e numere em sequência.
