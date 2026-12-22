# Arquitetura — Market Intelligence

## Visão de Componentes

```
┌──────────────────────────────────────────────────────────────────────┐
│                        Apache Airflow                                │
│                                                                      │
│  ┌─────────────┐   ┌──────────────────┐   ┌──────────────────────┐  │
│  │ mi_coleta   │   │ mi_processamento  │   │   mi_powerpoint      │  │
│  │ (06h diário)│──▶│ (07h diário)      │   │ (segunda 07h)        │  │
│  └─────────────┘   └──────────────────┘   └──────────────────────┘  │
│         │                  │  │                       │              │
└─────────┼──────────────────┼──┼───────────────────────┼──────────────┘
          │                  │  │                       │
          ▼                  ▼  ▼                       │
  ┌───────────────────────────────────┐                 │
  │         PostgreSQL                │                 │
  │                                   │                 ▼
  │  mi_fontes                        │         ┌──────────────┐
  │  mi_artigos         ◀─ coleta     │         │  IA gratuita │
  │  mi_artigos_proc    ◀─ IA         │         │ Groq/OpenRtr │
  │  mi_embeddings      ◀─ e5 local   │         └──────────────┘
  │  mi_coletas_log                   │
  └───────────────────────────────────┘
          │
          │ pgvector (busca semântica)
          ▼
  ┌───────────────────────────────────┐
  │   Agente Conversacional (RAG)     │
  │                                   │
  │   MVP: Streamlit                  │
  │   Produção: módulo React/Nexus    │
  └───────────────────────────────────┘
```

## Fluxo de Dados

### 1. Coleta (DAG: mi_coleta)
- Airflow dispara 9 tasks em paralelo (pool: 3 slots)
- Cada task instancia o scraper da fonte e chama `executar()`
- Artigos são salvos em `mi_artigos` com deduplicação por URL
- Resultado registrado em `mi_coletas_log`

### 1b. Texto completo (MKI-32; tarefa `baixar_textos` da coleta e DAG `backfill_texto`)
Todas as fontes vêm do feed do Google Notícias, que só traz título e link; o texto é baixado depois:
- `core/google_news.py` resolve `news.google.com/rss/articles/...` para a URL real (id antigo em base64 offline;
  id novo pelo endpoint `batchexecute` do próprio Google; último recurso, seguir redirecionamentos).
- `core/baixador_texto.py` baixa a página com limite de taxa POR SITE (`MI_TEXTO_INTERVALO_DOMINIO`), User-Agent de
  leitor corporativo e um disjuntor (5 respostas 401/403 seguidas de um site = para de bater nele na execução).
- `core/extrator_texto.py` extrai só o corpo (JSON-LD `articleBody` ou os parágrafos do menor container do artigo;
  sem menu, rodapé nem propaganda) com BeautifulSoup + lxml (sem dependência nova) e reconhece paywall/anti-robô.
- Resultado em `mi.artigos_texto`: `status` (`ok` | `paywall` | `erro`), `motivo`, `tentativas`, `ultima_tentativa`.
  Paywall (HTTP 401/402/403, marcador de assinatura, redirecionamento para login, desafio anti-robô) é definitivo;
  erro é tentado de novo após 6 h até `MI_TEXTO_MAX_TENTATIVAS` (3). O título continua valendo para quem fica sem texto.
- `core/texto_pipeline.py` orquestra em lotes e registra no log a contagem por fonte (`texto_contagem_fonte-*.sql`:
  total, com_texto, paywall, erro, pendente; `texto_repo.contagem_por_fonte()` serve a uma API futura).

#### Reprocessamento e vetores com o texto
- Classificação/resumo usam o texto completo (até `MI_TEXTO_MAX_CHARS_IA`, 6000 caracteres). `mi.artigos_processados.com_texto`
  marca o que foi feito com o texto; `core/reprocessamento.py` refaz os que já estavam processados só pelo título.
- Vetores (decisão): o vetor do ARTIGO continua sendo título + resumo (o resumo agora vem do texto completo), em
  `mi.embeddings` (`com_texto` marca os já regerados), o que mantém `mi.buscar_similares` igual. Além disso o texto é
  dividido em trechos de ~1.000 caracteres com 150 de sobreposição (até 12 por artigo, `core/chunker.py`), cada um com
  seu vetor e5 em `mi.artigos_trechos`. Cada trecho cabe nos 512 tokens do e5; nada é truncado e o chat acha o parágrafo.

### 2. Processamento (DAG: mi_processamento)
- Busca artigos com `processado = FALSE` (com `texto_completo` quando já baixado)
- Envia para a cadeia de provedores de IA (`core/provedores_ia.py`; padrão Groq/OpenRouter gratuitos, ver "Provedor de IA" abaixo)
- A IA retorna: categoria, score, tom, entidades, resumo_pt
- Salva em `mi_artigos_processados` e marca `mi_artigos.processado = TRUE`
- Para artigos com score >= 4: gera embedding LOCAL (multilingual-e5-small, 384 dim, prefixo `passage: `) e salva em `mi_embeddings`

#### Provedor de IA (classificação)
- `MI_IA_PROVEDORES` (padrão `groq,openrouter`, ambos gratuitos) define a ordem da cadeia. A Anthropic é paga e só entra se listada.
  Provedor sem chave é ignorado; em 429, 5xx, timeout ou JSON inválido passa ao próximo.
- Groq e OpenRouter usam API OpenAI-compatível com o modelo `MI_IA_MODELO` (padrão `openai/gpt-oss-120b`,
  diferente do `gpt-oss-120b` do Nexus para não disputar a cota diária) e esforço de raciocínio baixo.
  `MI_IA_INTERVALO_MIN_MS` (padrão 2500) espaça as chamadas para respeitar o limite por minuto.
- `mi.artigos_processados.modelo_ia` grava `provedor:modelo` de quem respondeu (ex.: `groq:openai/gpt-oss-120b`).
- Se todos os provedores devolverem 429 (cota do dia), o lote para, salva o que já classificou e registra no log
  quantos artigos ficaram; eles seguem `processado = FALSE` e entram na próxima execução.

### 3. Relatório Semanal (DAG: mi_powerpoint)
- Seleciona artigos da semana com score >= 7 (`core/relatorio_repo.py`: resumo feito do texto completo + início do texto)
- A cadeia de IA gratuita (`core/conteudo_pptx.py`, modo texto) gera os textos curados de cada seção do slide
- python-pptx monta o arquivo .pptx com o template
- Airflow envia por SMTP para lista de destinatários

### 4. Agente Conversacional (RAG)
- Usuário digita pergunta
- Sistema gera o embedding da pergunta com o mesmo modelo local (prefixo `query: `)
- pgvector retorna os 8 artigos mais similares (busca coseno) e `core/busca_trechos.py` acrescenta os trechos de
  texto mais parecidos com a pergunta (até 2 por artigo; até 3 artigos extras achados só pelo texto)
- Pergunta + artigos (com os trechos, que o modelo deve citar entre aspas) enviados à cadeia de IA gratuita (`core/chat_rag.py`, modo texto) como contexto
- A IA retorna resposta fundamentada com citação das fontes

## Decisões de Arquitetura (ADR)

### ADR-001: PostgreSQL + pgvector vs banco vetorial dedicado
**Decisão:** pgvector no PostgreSQL existente  
**Justificativa:** Volume esperado (~5.000 artigos/ano) está bem dentro da capacidade do pgvector. 
Elimina infraestrutura adicional e mantém tudo num único banco já gerenciado.  
**Trade-off:** Menor performance que Pinecone/Qdrant em escala de milhões de vetores (não é o caso).

### ADR-002: IA gratuita (decisão de 21/12/2026)
**Decisão:** só IA gratuita: Groq/OpenRouter (gpt-oss-120b) para texto e multilingual-e5-small local para embeddings. Nada de Anthropic nem OpenAI.  
**Justificativa:** custo zero; o Nexus já usa os mesmos recursos. Embeddings locais não saem da empresa.  
**Trade-off:** cota diária dos provedores gratuitos (a DAG retoma na execução seguinte) e CPU do servidor para os vetores.  

_Histórico (substituído):_ API Claude (Anthropic)  
**Justificativa:** Qualidade analítica superior para textos jornalísticos complexos. 
Custo estimado de US$ 100-200/mês é viável vs investimento de R$ 10.000-80.000 em GPU dedicada.  
**Trade-off:** Dados transitam por API externa (Anthropic tem política de não retenção de dados da API).

### ADR-003: Streamlit no MVP vs React direto
**Decisão:** Streamlit no MVP, React no Nexus na Fase 5  
**Justificativa:** Streamlit permite validar a experiência do usuário em 2 semanas. 
React entregaria o mesmo resultado em 4-6 semanas com risco maior antes da validação.  
**Trade-off:** Período de transição onde dois sistemas coexistem (Fases 3-4).
