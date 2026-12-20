# Market Intelligence — Assessoria à Alta Direção

Plataforma da Lorenzetti S.A. (TI/Sistemas) que coleta notícias de mercado, enriquece cada uma com IA (categoria, relevância,
tom, resumo em português) e entrega o resultado de três formas: um relatório semanal em PowerPoint, um agente conversacional
com busca semântica (RAG) e telas de leitura no Nexus.

> Este README descreve o sistema **como está hoje** (verificado em 20/12/2026), não o plano de março. Documentos irmãos:
> [arquitetura](docs/architecture.md) · [runbook operacional](docs/runbook.md) · [guia do usuário](docs/guia-usuario.md) ·
> [custos](docs/custos.md) · [decisões (ADR)](docs/adr/README.md).

## Entregas hoje

| Entrega | Onde roda | Estado |
|---|---|---|
| Coleta diária (9 fontes ativas) | Airflow, DAG `nexus.marketintelligence.coleta`, 06h (BRT) | Ativa |
| Processamento por IA + embeddings | Airflow, DAG `nexus.marketintelligence.processamento` | **Pausada** desde 19/12 (ver runbook, incidente) |
| Relatório semanal PowerPoint | Airflow, DAG `nexus.marketintelligence.powerpoint` | Disparada pela de processamento |
| Agente Streamlit (MVP) | serviço systemd `marketIntelligence`, porta 8501 | Em execução (cópia em `/opt/projetos/marketIntelligence`) |
| Chat, Notícias e Relatórios no Nexus | `nexusApi` (`/api/v1/market-intelligence/*`) + programas `NXIMCH0010`, `NXIMNT0010`, `NXIMRL0010` | Em produção (MKI-17, MKI-18) |

## Arquitetura em uma figura

```
Fontes (RSS / Google News RSS / API)
        │
        ▼
 DAG coleta ──▶ PostgreSQL  banco market_intelligence, schema mi
        │            fontes · artigos · artigos_processados · embeddings (pgvector) · execucoes_log
        ▼
 DAG processamento ── IA (Claude) ──▶ artigos_processados
        │  └─ gerar_embeddings (OpenAI, 1536d) ──▶ mi.embeddings (índice HNSW)
        ▼
 DAG powerpoint ──▶ .pptx (pasta output/) + e-mail

 Leitura:  Streamlit (MVP, porta 8501)   ─┐
           nexusApi /market-intelligence ─┴─▶ lê mi.v_artigos_completos
                                              (o chat usa índice em memória com modelo local de 384 dimensões)
```

O chat do Nexus **não** usa `mi.embeddings` (ver [ADR-003](docs/adr/ADR-003-dois-espacos-de-vetores.md)).

## Estrutura do repositório

```
agente.py              Agente Streamlit (chat + gestão de fontes + ticker financeiro)
testar_powerpoint.py   Gera um PPTX de teste
core/                  Repositórios e pipelines (db, artigos, processados, embeddings, processador_ia, gerador_pptx)
scrapers/              Coleta: RssGenericScraper + scrapers de API (World Bank, TradeMap: stubs)
embeddings/            Cliente de embeddings (OpenAI)
dags/                  mi_coleta.py, mi_processamento.py, mi_powerpoint.py (dag_id nexus.marketintelligence.*)
migrations/            000 a 003: banco, schema, seed das fontes, autenticação RSS
docs/                  Esta documentação
output/                PPTX gerados (fora do git)
```

## Dependências

Python **3.8** no servidor: usar `Optional[X]`, `Dict`, `List` de `typing`; nada de emoji em `.py`.
Pacotes em `requirements.txt` (feedparser, requests, beautifulsoup4, lxml, psycopg2-binary, anthropic, openai, python-pptx,
streamlit, python-dotenv, tenacity, loguru). Infraestrutura: Apache Airflow 2.10 (`/opt/airflow-prod`), PostgreSQL 12
com a extensão pgvector 0.7.4 (cluster compartilhado com o Nexus) e SMTP para o e-mail do relatório.

## Variáveis de ambiente (só os nomes; valores nunca vão para o git)

O `.env` fica na raiz do repositório no servidor; `.env.example` é o modelo. As DAGs e o serviço Streamlit leem o mesmo arquivo.

| Grupo | Variáveis |
|---|---|
| Banco | `MI_DB_HOST`, `MI_DB_PORT`, `MI_DB_NAME`, `MI_DB_USER`, `MI_DB_PASSWORD` |
| IA (Claude) | `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL`, `ANTHROPIC_MAX_TOKENS` |
| Embeddings | `OPENAI_API_KEY`, `OPENAI_EMBEDDING_MODEL` |
| E-mail do relatório | `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `PPTX_RECIPIENTS` |
| Regras de negócio | `MI_SCORE_MIN_EMBEDDING`, `MI_SCORE_MIN_PPTX`, `MI_MAX_ARTIGOS_POR_FONTE`, `MI_EMBEDDING_DIAS_MAX` |
| Raiz do projeto nas DAGs | `MI_PROJECT_ROOT` (opcional; padrão `/home/mano/projetos/datasul/marketIntelligence`) |
| Provedor de IA configurável (**em revisão**) | `MI_IA_PROVEDORES`, `MI_IA_MODELO`, `MI_IA_INTERVALO_MIN_MS`, `MI_IA_TIMEOUT_MS`, `MI_IA_MAX_TOKENS`, `GROQ_API_KEY`, `OPENROUTER_API_KEY` |

Do lado do `nexusApi` (chat e leitura): `MI_CHAT_LIMITE_HORA`, `MI_CHAT_TOP_K`, `MI_CHAT_LIMIAR_SIMILARIDADE`,
`MI_CHAT_RELEVANCIA_MINIMA`, `MI_CHAT_DIAS_PADRAO`, `MI_CHAT_MAX_ARTIGOS_INDICE`, `MI_CHAT_REFRESH_MS`, `MI_CHAT_MAX_TOKENS`,
`MI_EMBEDDINGS_CACHE_PATH`, `MI_RELATORIOS_DIR` (pasta dos `.pptx`, visível à API) e a cadeia `IA_*` da API.

## Provedor de IA configurável (em revisão)

A branch `feat/mi-provedor-ia-configuravel`, ainda **não** mesclada, troca a chamada direta ao Claude por uma cadeia de
provedores (`core/provedores_ia.py`): `MI_IA_PROVEDORES` define a ordem (ex.: `groq,openrouter,anthropic`); provedor sem chave
é ignorado; em 429, 5xx, timeout ou JSON inválido passa ao próximo; cota esgotada interrompe o lote sem perder o que já foi
classificado. **O padrão não muda: sem a variável, só a Anthropic (Claude) é usada.** Enquanto a branch não for mesclada,
nada disso vale em produção.

## Banco de dados

Banco `market_intelligence`, schema `mi`, role `mi_app`. Tabelas: `fontes`, `artigos`, `artigos_processados` (1:1),
`embeddings` (vetor de 1536 dimensões, índice HNSW `idx_embeddings_hnsw`, cosseno), `execucoes_log`. Views: `v_artigos_completos`,
`v_saude_coleta`. Função: `buscar_similares(vetor, top_k, categoria, score_min, dias_max)`.
Regras de código: fonte sempre resolvida por `slug`; scrapers não escrevem SQL (tudo passa por `core/*_repo.py`).

## Contato

Responsável: Antonio Carlos Mano, TI/Sistemas. Projeto Linear: Market Intelligence (prefixo MKI).
