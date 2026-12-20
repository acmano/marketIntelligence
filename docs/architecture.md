# Arquitetura — Market Intelligence

Estado verificado em 20/12/2026. As decisões e seus motivos estão em [adr/](adr/README.md).

## Componentes

| Componente | Tecnologia | Onde |
|---|---|---|
| Orquestração | Apache Airflow 2.10 | `/opt/airflow-prod`; DAGs publicadas em `/opt/airflow-prod/dags/nexus/marketintelligence/` |
| Coleta | Python 3.8, feedparser, requests | `scrapers/`, `core/artigos_repo.py` |
| Banco | PostgreSQL 12 + pgvector 0.7.4 | banco `market_intelligence`, schema `mi`, role `mi_app`; cluster **compartilhado com o Nexus** |
| IA de classificação | API Claude (Anthropic) | `core/processador_ia.py`; modelo em `ANTHROPIC_MODEL` |
| Embeddings do pipeline | OpenAI `text-embedding-3-small` (1536 dimensões) | `embeddings/generator.py`, `core/pipeline_embeddings.py` |
| Relatório | python-pptx + SMTP | `core/gerador_pptx.py`, DAG `powerpoint` |
| Agente MVP | Streamlit | `agente.py`, serviço systemd `marketIntelligence`, porta 8501 |
| Agente e telas no Nexus | `nexusApi` + programas | `/api/v1/market-intelligence/{chat,noticias,relatorios}`; `NXIMCH0010`, `NXIMNT0010`, `NXIMRL0010` |

## DAGs (Airflow)

| DAG | Agenda | Tarefas |
|---|---|---|
| `nexus.marketintelligence.coleta` | `0 9 * * *` (UTC) = 06h BRT | `carregar_fontes_ativas` → `coletar` (uma instância por fonte, *dynamic task mapping*) → `disparar_processamento` |
| `nexus.marketintelligence.processamento` | sem agenda (disparada pela coleta) | `classificar_e_resumir` (até 200 artigos) → `gerar_embeddings` (até 300) → `disparar_powerpoint_segunda` |
| `nexus.marketintelligence.powerpoint` | sem agenda (disparada pela processamento) | `selecionar_artigos` → `gerar_powerpoint` → `enviar_email` |

Observações lidas no código: `max_active_runs=1` nas três; tentativas 3 (coleta), 2 (processamento), 1 (powerpoint); o gatilho
`disparar_powerpoint_segunda` **não filtra o dia da semana** (a função `deve_disparar_powerpoint` existe, mas não está ligada a
nada); a pasta `output/` só tem PPTX de março. Conferir no Airflow se o relatório está saindo na segunda-feira.

## Fluxo de dados

1. **Coleta.** Fontes ativas de `mi.fontes`. `tipo='rss'` usa o `RssGenericScraper` (nenhum código novo por fonte); `world-bank`
   e `trademap` têm scrapers próprios e hoje são *stubs* (não coletam). Deduplicação por URL. Cada execução grava em `mi.execucoes_log`.
2. **Classificação.** Artigos com `processado = FALSE` vão à IA, que devolve categoria, relevância (0 a 10), tom, entidades e resumo
   em português; grava em `mi.artigos_processados` (1:1) e marca o artigo como processado.
3. **Embeddings.** Artigos com relevância >= `MI_SCORE_MIN_EMBEDDING` (4) e sem vetor viram vetores de 1536 dimensões em `mi.embeddings`
   (`INSERT ... ON CONFLICT (artigo_id) DO UPDATE`), com índice HNSW (`vector_cosine_ops`, m=16, ef_construction=64).
4. **Relatório.** Artigos da semana com relevância >= `MI_SCORE_MIN_PPTX` (7); a IA redige as seções; o `.pptx` é gravado em `output/` e enviado por e-mail.
5. **Leitura.**
   - *Streamlit:* busca por similaridade em `mi.embeddings` (pergunta vetorizada pela OpenAI), resposta pelo Claude.
   - *Nexus:* a API monta um índice **em memória** dos até 5000 artigos mais recentes de `mi.v_artigos_completos` (relevância >= 4),
     vetorizados com o modelo local de embeddings da API (384 dimensões), recarregado a cada 30 minutos. Limite de 20 perguntas por usuário por hora.
     Notícias e relatórios são leituras (`GET`) guardadas pelos programas `NXIMNT0010` e `NXIMRL0010`. Cada operação existe também
     no dispatch (`marketintelligence.chat|noticias|relatorios`: GraphQL, WebSocket e gRPC).

## Estado dos dados (20/12/2026, contagem direta)

12.279 artigos coletados; 1.018 processados pela IA; 375 embeddings; 9 fontes ativas. A distância entre coletados e processados é a
fila acumulada desde que o processamento foi pausado (e a limitação de 200 por execução).

## Pontos de atenção

- **Cluster PostgreSQL compartilhado.** Uma falha no `mi.embeddings` derruba também o Nexus, o Airflow e o Grafana (incidente de 19/12; ver runbook).
- **Streamlit em produção é uma cópia** em `/opt/projetos/marketIntelligence` (usuário `dev-loren`), não o diretório do repositório; as mudanças do repositório (gestão de fontes, ticker) só chegam lá copiando e reiniciando o serviço. O `.env` lido é o do repositório.
- **Relatórios não têm registro em banco**: só o arquivo. A API lista a pasta `MI_RELATORIOS_DIR`.
