# Market Intelligence — Contexto para Claude Code

## O que é este projeto

Plataforma de inteligência de mercado da Lorenzetti S.A. para a Assessoria à Alta Direção.
Coleta notícias de fontes internacionais, processa via IA gratuita (Groq/OpenRouter) e entrega via:
- Agente conversacional com RAG (Streamlit, porta 8501)
- Relatório semanal PowerPoint (gerado todo domingo, enviado segunda às 07h)

## Localização no servidor

```
/home/mano/projetos/datasul/marketIntelligence/
```

Mesmo nível de: `nexus/`, `nexusApi/`, `nexusDocs/`

## Stack

| Camada | Tecnologia |
|---|---|
| Orquestração | Apache Airflow prod (`/opt/airflow-prod`) |
| Coleta | Python 3.8 + feedparser + requests (Google News RSS) |
| Banco | PostgreSQL — banco `market_intelligence`, schema `mi`, role `mi_app` |
| Busca semântica | pgvector (extensão instalada) |
| IA — texto (classificação, chat, PowerPoint) | Só IA GRATUITA: cadeia Groq → OpenRouter, modelo openai/gpt-oss-120b (`core/provedores_ia.py`) |
| IA — embeddings | Local e gratuito: multilingual-e5-small (384 dimensões, onnxruntime em CPU; o mesmo modelo do Nexus) |
| Relatório | python-pptx |
| Agente MVP | Streamlit 1.40.1 |

## Python

Versão: **3.8.10** — atenção às incompatibilidades:
- Usar `Optional[X]` em vez de `X | None`
- Usar `Dict[X, Y]`, `List[X]`, `Type[X]` de `typing` em vez de `dict[x,y]`, `list[x]`
- Nunca usar emojis em arquivos `.py` — causam corrupção de encoding no servidor

## Estrutura do repositório

```
marketIntelligence/
├── agente.py               # Agente Streamlit (MVP) — porta 8501
├── testar_powerpoint.py    # Script standalone para testar geração de PPTX
├── CLAUDE.md               # Este arquivo
├── .env                    # Credenciais (nunca commitar)
├── .env.example            # Template de variáveis
├── requirements.txt
├── core/
│   ├── db.py               # Pool de conexões PostgreSQL
│   ├── fontes_repo.py      # Lookup de fontes por slug (sem hardcode)
│   ├── artigos_repo.py     # CRUD de artigos
│   ├── provedores_ia.py    # Cadeia de provedores de IA gratuita (groq/openrouter; modo JSON e modo texto)
│   ├── processados_repo.py # Persistência dos resultados da IA
│   ├── processador_ia.py   # Pipeline de IA gratuita (classificação, resumo, entidades)
│   ├── embeddings_repo.py  # CRUD de embeddings
│   ├── pipeline_embeddings.py  # Geração de embeddings em lote (re-embed em lotes)
│   ├── google_news.py      # Resolve link news.google.com para a URL real da matéria
│   ├── extrator_texto.py   # Corpo da matéria (JSON-LD/DOM) + detecção de paywall
│   ├── baixador_texto.py   # Download com limite por site, disjuntor 401/403
│   ├── texto_repo.py / texto_pipeline.py / tarefas_texto.py  # mi.artigos_texto, lotes, contagem por fonte
│   ├── reprocessamento.py  # Reclassifica/resume com o texto completo
│   ├── chunker.py / trechos_repo.py / pipeline_trechos.py / busca_trechos.py  # trechos vetorizados e busca do chat
│   ├── relatorio_repo.py   # Artigos da semana (PowerPoint) com início do texto
│   ├── sql.py + queries/   # SQL sempre em .sql (<nome>-projecao.sql + <nome>-filtro.sql)
│   ├── chat_rag.py         # Resposta do chat do agente (contexto + cadeia de texto)
│   ├── conteudo_pptx.py    # Textos das seções do PowerPoint (cadeia de texto)
│   ├── gerador_pptx.py     # Geração do PowerPoint com python-pptx
│   └── series_{fontes,repo,coleta,contexto}.py  # séries numéricas e bloco do chat (MKI-34)
├── scrapers/
│   ├── base_scraper.py     # Classe base (retry automático, sem SQL direto)
│   ├── rss_scrapers.py     # Reuters, ICIS, Plastics News, Bloomberg, FT
│   └── api_scrapers.py     # ABIPLAST, ABIQUIM (RSS), World Bank e TradeMap (stubs)
├── embeddings/
│   └── generator.py        # multilingual-e5-small local (prefixos query:/passage:)
├── dags/
│   ├── mi_coleta.py        # DAG diária 06h — coleta → dispara mi_processamento
│   ├── mi_processamento.py # DAG sem schedule — processa IA → dispara mi_powerpoint (seg)
│   ├── mi_powerpoint.py    # DAG sem schedule — gera e envia PPTX por email
│   ├── mi_series.py        # DAGs das séries numéricas (diária e mensal)
│   └── mi_backfill_texto.py # DAG manual — texto completo do histórico (MKI-32)
├── migrations/
│   ├── 000_create_database.sql
│   ├── 001_create_schema.sql
│   └── 002_seed_fontes.sql
├── output/                 # PowerPoints gerados (gitignore)
└── docs/
    ├── architecture.md
    └── runbook.md
```

## Banco de dados

**Conexão:**
```
Host:   10.107.0.56 (ou variável MI_DB_HOST)
Banco:  market_intelligence
Schema: mi (search_path configurado na role)
User:   mi_app
```

**Tabelas principais:**
- `mi.fontes` — cadastro de fontes (lookup por `slug`, nunca por ID)
- `mi.artigos` — artigos brutos coletados (deduplicação por URL)
- `mi.artigos_processados` — enriquecimento por IA (1:1 com artigos)
- `mi.embeddings` — vetores pgvector 384d (multilingual-e5-small; migração 004)
- `mi.artigos_texto` — texto completo + status ok/paywall/erro por artigo (migração 005, MKI-32)
- `mi.artigos_trechos` — trechos do texto com vetor 384d, usados pelo chat (migração 005)
- `mi.execucoes_log` — histórico de execuções das DAGs

**Views úteis:**
- `mi.v_artigos_completos` — join desnormalizado para consultas
- `mi.v_saude_coleta` — dashboard de saúde por fonte

**Função de busca semântica:**
```sql
SELECT * FROM mi.buscar_similares(
    vetor::vector,
    top_k::integer,
    categoria::mi.categoria_artigo,  -- NULL para todas
    score_min::smallint,
    dias_max::integer
);
```

## Fontes de coleta (notícias)

Cadastro em `mi.fontes`; a coleta lê `url_rss`. Feed direto = texto completo legível; Google News =
quase sempre paywall (Reuters, Bloomberg, FT, Plastics News). Migração 006 (MKI-34) traz as 13 novas e
passa ABIQUIM e ABIPLAST ao feed direto.

| Slug | Nome | Categoria | Feed |
|---|---|---|---|
| reuters-commodities | Reuters Commodities | petroquimica | Google News |
| icis | ICIS | petroquimica | Google News |
| plastics-news | Plastics News | industria_plastica | Google News |
| bloomberg | Bloomberg Markets | economia_global | Google News |
| financial-times | Financial Times | geopolitica | Google News |
| abiplast | ABIPLAST | setor_nacional | direto |
| abiquim | ABIQUIM | setor_nacional | direto |
| abal | ABAL | setor_nacional | direto |
| brasil-mineral | Brasil Mineral | setor_nacional | direto |
| portos-e-navios | Portos e Navios | comercio_exterior | direto |
| plastico-moderno | Plástico Moderno | industria_plastica | direto |
| mining-copper / mining-aluminum / mining-iron-ore | Mining.com | economia_global | direto |
| copper-alliance | Copper Development Association | economia_global | direto |
| chemengonline | Chemical Engineering | petroquimica | direto |
| plastics-engineering | Plastics Engineering (SPE) | industria_plastica | direto |
| packaging-dive | Packaging Dive | industria_plastica | direto |
| agencia-brasil-economia | Agência Brasil (com filtro de palavras-chave) | setor_nacional | direto |
| infomoney-mercados | InfoMoney (com filtro de palavras-chave) | setor_nacional | direto |
| world-bank, trademap | stubs, não coletam notícia | | |

## Séries numéricas (preço e índice)

Migração 007; DAGs `nexus.marketintelligence.series_diarias` / `series_mensais` (`dags/mi_series.py`).
Cadastro e sinônimos do chat em `mi.serie` / `mi.serie_sinonimo` (série nova de um provedor existente
= só INSERT). Contas (variação 3/6/12 meses, volatilidade, frequência de alta) na view
`mi.v_serie_resumo`, usada pelo agente e pela nexusApi.

| Provedor (sem chave) | Séries | Frequência |
|---|---|---|
| World Bank Pink Sheet | Brent, gás natural EUA e Europa, cobre, alumínio, zinco, níquel, estanho, minério de ferro | mensal |
| FRED (CSV) | índice de resinas (WPU066) e de termoplásticos (WPU0662) dos EUA | mensal |
| Comex Stat (MDIC) | preço médio FOB de importação de PP, PEAD, PVC e ABS | mensal |
| BCB SGS | USD/BRL (diária), IPCA, IGP-M | diária / mensal |

**Sem fonte gratuita:** preço de resina (PP, PE, PVC, ABS) no mercado interno brasileiro, preço de
polipropileno spot/contrato internacional (ICIS e afins são pagos), nafta, aço plano/latão no Brasil e
componentes eletrônicos. Não criar proxy sem rotular a limitação em `mi.serie.limitacao`.

## Airflow

**Instância prod:** `/opt/airflow-prod`
**DAGs:**  `/opt/airflow-prod/dags/`
**Executar comandos:**
```bash
AIRFLOW_HOME=/opt/airflow-prod /opt/airflow-prod/venv/bin/airflow <comando>
```
**Copiar DAG:**
```bash
sudo cp dags/mi_coleta.py /opt/airflow-prod/dags/
```
**Executor:** SequentialExecutor (sem paralelismo)

**Fluxo encadeado:**
```
mi_coleta (06h diário)
    └── TriggerDagRunOperator → mi_processamento
            └── TriggerDagRunOperator → mi_powerpoint (apenas segundas-feiras)
```

## Agente Streamlit

**Executar:**
```bash
cd /home/mano/projetos/datasul/marketIntelligence
streamlit run agente.py --server.port 8501 --server.address 0.0.0.0
```

**Acesso:** `http://10.107.0.56:8501`

**Ticker financeiro:** Yahoo Finance via requests (sem yfinance — incompatível com Python 3.8)
Ativos: USD/BRL, EUR/BRL, Ouro, Prata, Brent, LME Cobre, LME Alumínio, LME Zinco, IBOV, S&P 500, Nasdaq

## Variáveis de ambiente (.env)

```
MI_DB_HOST=10.107.0.56
MI_DB_PORT=5432
MI_DB_NAME=market_intelligence
MI_DB_USER=mi_app
MI_DB_PASSWORD=...
MI_IA_PROVEDORES=groq,openrouter  # padrão; gratuitos. NUNCA incluir anthropic (pago)
MI_IA_MODELO=openai/gpt-oss-120b  # modelo dos provedores groq/openrouter
GROQ_API_KEY=...
OPENROUTER_API_KEY=...
MI_EMBEDDING_CACHE_DIR=/opt/mi-modelos  # onde fica o modelo local (~120 MB; baixado 1x)
MI_EMBEDDING_LIMITE_EXEC=300  # artigos por execução da DAG (0 = todos)
MI_SCORE_MIN_EMBEDDING=4
MI_SCORE_MIN_PPTX=7
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=...
SMTP_PASSWORD=...
SMTP_FROM=...
```

## Backlog Linear

Projeto: **Market Intelligence — Assessoria à Alta Direção** (prefixo MKI)
URL: https://linear.app/nexusbymano/project/market-intelligence-assessoria-a-alta-direcao-cf46176dae88

Issues pendentes relevantes:
- **MKI-12** — Sessão de validação com usuários (In Progress)
- **MKI-13** — Ajustes pós-validação e refinamento de prompts
- **MKI-14** — Monitoramento de saúde e alertas operacionais
- **MKI-15** — Documentação técnica
- **MKI-22** — Tela de gerenciamento de fontes na UI
- **MKI-23** — Ticker financeiro (concluído nesta sessão)

## Regras importantes

1. **Nunca hardcode IDs** — fontes sempre resolvidas por `slug` via `core.fontes_repo.get_by_slug()`
2. **Scrapers não tocam SQL** — toda persistência passa pelos repositórios em `core/`
3. **Python 3.8** — sem syntax moderna de tipos
4. **SQL nunca em `.py`**: arquivos em `core/queries/`, carregados por `core/sql.py`
5. **Sem emojis em .py** — causam corrupção de encoding
6. **Arquivos .env nunca vão para o git**
