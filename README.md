# Market Intelligence — Assessoria à Alta Direção

> Plataforma de coleta, processamento e entrega de inteligência de mercado com IA.
> Lorenzetti S.A. — Departamento de TI/Sistemas

---

## Visão Geral

Sistema contínuo de monitoramento de notícias relevantes para dois eixos estratégicos da Lorenzetti:

- **Matérias-primas plásticas** (PP, Nylon, ABS) — preços, disponibilidade, geopolítica de produtores
- **Mercados de exportação** — demanda, regulação e concorrência nos países importadores

### Entregas

| Entrega | Descrição | Frequência |
|---|---|---|
| PowerPoint semanal | Relatório curado por IA com top notícias e análise preditiva | Toda segunda-feira às 07h |
| Agente conversacional | Interface de perguntas em linguagem natural com RAG | Sob demanda (Streamlit → Nexus) |

---

## Arquitetura

```
Fontes (RSS/APIs/Scrapers)
        │
        ▼
[DAG: mi_coleta] ── Airflow ──▶ PostgreSQL (mi_artigos)
        │
        ▼
[DAG: mi_processamento] ── IA gratuita ──▶ PostgreSQL (mi_artigos_processados)
        │                                         │
        ▼                                         ▼
[DAG: mi_powerpoint]                    pgvector (mi_embeddings)
        │                                         │
        ▼                                         ▼
  E-mail (.pptx)                     Agente RAG (Streamlit → Nexus)
```

---

## Fontes e séries

Notícias: 22 fontes em `mi.fontes` (feeds diretos com texto completo, mais as do Google News). Séries numéricas
gratuitas de preço e índice (World Bank Pink Sheet, FRED, Comex Stat, BCB SGS) em `mi.serie`, usadas pelo chat.
Tabela completa, o que não tem fonte gratuita e como cadastrar: `CLAUDE.md`; implantação: `docs/runbook.md`.

## Stack Tecnológica

| Camada | Tecnologia |
|---|---|
| Orquestração | Apache Airflow |
| Coleta | Python + feedparser + requests + BeautifulSoup4 |
| Armazenamento | PostgreSQL + extensão pgvector |
| Inteligência Artificial | Só IA gratuita: Groq → OpenRouter (openai/gpt-oss-120b) |
| Embeddings | Local e gratuito: multilingual-e5-small (384 dim, onnxruntime) |
| Relatório Semanal | python-pptx |
| Agente MVP | Streamlit |
| Agente Final | React (módulo Nexus) + lordtsapi |

---

## Estrutura do Repositório

```
marketIntelligence/
├── dags/                   # DAGs do Apache Airflow
│   ├── mi_coleta.py        # Coleta diária de notícias (06h)
│   ├── mi_processamento.py # Enriquecimento por IA (classificação, resumo, reprocesso com texto, embeddings, trechos)
│   ├── mi_backfill_texto.py # Manual: texto completo do histórico em lotes (MKI-32)
│   └── mi_powerpoint.py    # Geração e envio do PowerPoint semanal (segunda 07h)
├── scrapers/               # Módulos de coleta por fonte
│   ├── base_scraper.py     # Classe base com interface comum
│   ├── reuters.py
│   ├── icis.py
│   ├── plastics_news.py
│   ├── world_bank.py
│   ├── trademap.py
│   ├── bloomberg.py
│   ├── financial_times.py
│   ├── abiplast.py
│   └── abiquim.py
├── embeddings/             # Pipeline de geração de vetores
│   └── generator.py
├── migrations/             # Scripts SQL versionados
│   ├── 001_create_schema.sql
│   └── 002_seed_fontes.sql
├── docs/                   # Documentação técnica
│   ├── architecture.md
│   └── runbook.md
├── tests/                  # Testes unitários e de integração
├── .env.example            # Variáveis de ambiente necessárias
├── .gitignore
├── requirements.txt
└── README.md               # Este arquivo
```

---

## Configuração

### 1. Variáveis de ambiente

Copie `.env.example` para `.env` e preencha:

```bash
cp .env.example .env
```

### 2. Instalar dependências Python

```bash
pip install -r requirements.txt
```

### 3. Aplicar migrations no PostgreSQL

```bash
psql -U <usuario> -d <banco> -f migrations/001_create_schema.sql
psql -U <usuario> -d <banco> -f migrations/002_seed_fontes.sql
# ... 003 e 004, e a 005 (texto completo das matérias, MKI-32):
psql -U <usuario> -d <banco> -f migrations/005_texto_completo.sql
```

Texto completo: a coleta resolve o link do Google Notícias, baixa a matéria (limite de taxa por site) e grava em
`mi.artigos_texto` com status `ok`/`paywall`/`erro`; classificação, resumo, vetores, chat e PowerPoint usam esse texto.
O histórico é recuperado pela DAG manual `nexus.marketintelligence.backfill_texto`. Detalhes em `docs/architecture.md` e `docs/runbook.md`.

### 4. Copiar DAGs para o Airflow

```bash
cp dags/*.py $AIRFLOW_HOME/dags/
```

---

## Roadmap

| Fase | Período | Marco |
|---|---|---|
| Fase 1 — Infraestrutura e Coleta | Semanas 1–2 | Primeiro lote de artigos coletados |
| Fase 2 — Pipeline de IA | Semanas 3–4 | Base de dados enriquecida |
| Fase 3 — MVP | Semana 5 | MVP validado com usuários |
| Fase 4 — Refinamento | Semanas 6–7 | Sistema estável em produção |
| Fase 5 — Nexus | Semanas 8–11 | Versão final no Nexus |

---

## Custo Operacional Estimado

| Item | Custo |
|---|---|
| IA de texto (Groq/OpenRouter, cotas gratuitas) | R$ 0 |
| Embeddings (modelo local) | R$ 0 |
| Infraestrutura | R$ 0 (servidores existentes) |
| **Total** | **R$ 0** |

---

## Contato

**Responsável:** Antonio Carlos Mano — TI/Sistemas  
**Projeto Linear:** [Market Intelligence — MKI](https://linear.app/nexusbymano/project/market-intelligence-assessoria-a-alta-direcao-cf46176dae88)
