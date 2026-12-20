# Runbook operacional — Market Intelligence

Guia para uma pessoa da TI operar o Market Intelligence. Os comandos aqui são **instruções para quem opera**; nenhum deles deve ser
automatizado sem revisão. Estado verificado em 20/12/2026. Onde o texto diz "conferir", o item não pôde ser confirmado a partir do servidor.

## 1. Incidente conhecido: o PostgreSQL entrou em recuperação (19/12/2026)

**O que aconteceu.** Na noite de 19/12 o cluster PostgreSQL (compartilhado com o Nexus, o Airflow e o Grafana) reiniciou os
processos em modo de recuperação várias vezes. Os logs mostram: de 23:16 a 23:51, **1.826** processos do servidor terminaram com
`signal 4: Illegal instruction` (SIGILL), e **todos** estavam executando `INSERT INTO mi.embeddings (artigo_id, embedding, modelo)`, a
gravação da tarefa `gerar_embeddings` da DAG de processamento. Cada morte derruba todas as conexões do cluster
(`terminating connection because of crash of another server process`) e o servidor volta por recuperação. A gravação de `mi.embeddings`
tem o índice HNSW (`idx_embeddings_hnsw`) do pgvector.

**Causa: provável, ainda não confirmada.** O binário da extensão (`/usr/lib/postgresql/12/lib/vector.so`, pgvector 0.7.4) contém
21 instruções AVX-512 (registradores `zmm`), e a CPU vista por este servidor **não expõe AVX-512** (só AVX2, FMA e F16C). É o
quadro típico de um binário compilado com `-march=native` em outra CPU. Falta explicar por que as 375 gravações anteriores
funcionaram (possível mudança da CPU exposta à máquina virtual). Isto é hipótese: a confirmação cabe à TI/DBA.

**Estado atual.** A DAG `nexus.marketintelligence.processamento` está **pausada** até a causa ser confirmada (informação do responsável em
19/12; o estado no Airflow deve ser conferido na tela). A coleta segue ativa; os artigos novos ficam sem resumo e sem vetor. Em 20/12
havia 12.279 artigos, 1.018 processados e 375 vetores. Não houve nova morte de processo no log de 20/12 até a hora da verificação.

**Procedimento seguro (não despausar sem isto).**

1. Confira o log do PostgreSQL antes de tudo. Procure mortes por sinal e o comando em execução:
   ```bash
   sudo grep -c "terminated by signal" /var/log/postgresql/postgresql-12-main.log
   sudo grep -A1 "Failed process was running" /var/log/postgresql/postgresql-12-main.log | tail -20
   ```
   Para o dia anterior, use `postgresql-12-main.log.1`. **Se houver `signal 4` ou `signal 11` recente, não despause.**
2. Confirme a hipótese (somente leitura): `grep -c avx512 /proc/cpuinfo` (0 = a CPU não expõe) e `objdump -d /usr/lib/postgresql/12/lib/vector.so | grep -c zmm` (maior que 0 = o binário usa).
3. Corrija a causa com o DBA, em janela combinada: recompilar/reinstalar o pgvector sem `-march=native` (ou instalar o pacote correspondente à CPU) e reiniciar o PostgreSQL; ou, como alternativa, retirar o índice HNSW de `mi.embeddings` (a busca do Streamlit fica mais lenta, não quebra). Essas mudanças são DDL/instalação: peça a quem tem a responsabilidade.
4. Teste a gravação **com um registro** fora do horário de uso, observando o log em outro terminal, antes de liberar o lote inteiro. Um `INSERT` manual de um vetor em `mi.embeddings` só deve ser feito depois do passo 3, por quem for corrigir.
5. Só então despause a DAG de processamento (tela do Airflow, interruptor da DAG) e acompanhe a primeira execução inteira no log.
6. Se a DAG já tiver execuções acumuladas ou disparos feitos enquanto pausada, não deixe muitos juntos: `max_active_runs=1` as serializa, mas cada uma processa até 200 artigos por vez; a fila de 11 mil artigos leva dezenas de execuções.

**Alternativa sem risco para o cluster.** Despausar só a classificação (sem `gerar_embeddings`) exige alterar a DAG; é mudança de código, fora deste runbook. O chat do Nexus não usa `mi.embeddings`; só o Streamlit usa, e a busca dele passa pelo mesmo índice HNSW: até a causa ser confirmada, evite perguntar no Streamlit.

## 2. Verificar a saúde

**Serviços.**
```bash
systemctl status marketIntelligence       # Streamlit, porta 8501 (só leitura)
```
Airflow: abra a tela do Airflow de produção e veja as três DAGs `nexus.marketintelligence.*` (interruptor, última execução, tarefas vermelhas).

**Banco** (somente leitura, via `psql` com a role de leitura, ou `pg-mi`):
```sql
-- Coleta nas últimas 24 h, por fonte
SELECT f.slug, count(*) AS novos_24h
FROM mi.artigos a JOIN mi.fontes f ON f.id = a.fonte_id
WHERE a.coletado_em >= now() - interval '24 hours'
GROUP BY f.slug ORDER BY 2 DESC;

-- Falhas de coleta nas últimas 24 h
SELECT dag_id, fonte_id, erro, iniciado_em
FROM mi.execucoes_log
WHERE status = 'error' AND iniciado_em >= now() - interval '24 hours';

-- Fila de processamento e cobertura
SELECT (SELECT count(*) FROM mi.artigos WHERE NOT processado) AS pendentes,
       (SELECT count(*) FROM mi.artigos_processados)          AS processados,
       (SELECT count(*) FROM mi.embeddings)                   AS vetores;
```
A view `mi.v_saude_coleta` resume a saúde por fonte.

**Sinais de alerta.** Coleta sem artigos novos por mais de um dia; `pendentes` crescendo (processamento parado); qualquer `terminated by signal` no log do PostgreSQL; e-mail de falha das DAGs (`email_on_failure`).

**API do Nexus.** `GET /api/v1/market-intelligence/noticias` (com o token) devolve as notícias; `POST .../chat` responde `503 MI_CHAT_IA_INDISPONIVEL` quando nenhum provedor de IA responde e `429 MI_CHAT_LIMITE_EXCEDIDO` no limite de 20 por hora.

## 3. Reiniciar serviços

Nunca reinicie o PostgreSQL por conta própria: ele é do Nexus inteiro.

- **Streamlit (MVP):**
  ```bash
  sudo systemctl restart marketIntelligence
  ```
  O serviço roda a cópia em `/opt/projetos/marketIntelligence` e lê o `.env` do repositório. Para levar código novo, copie os arquivos do repositório para essa pasta antes de reiniciar.
- **Airflow:** use o procedimento do Airflow de produção da TI; as DAGs são relidas sozinhas, sem reiniciar. Para publicar DAGs alteradas, use o publicador versionado (`nexusApi/docs/ops/publicar-dags-airflow.md`): primeiro o dry-run, depois `--aplicar`.
- **API (`nexusApi`):** procedimento de deploy da API. O índice do chat se reconstrói sozinho na primeira pergunta e a cada 30 minutos.

## 4. Procedimentos comuns

**Disparar a coleta ou o relatório manualmente:** na tela do Airflow, botão "Trigger DAG" da DAG desejada. Para o relatório, confira antes `PPTX_RECIPIENTS`. A DAG de processamento só depois do item 1.

**Reprocessar artigos de uma fonte** (escrita no banco, por quem tem a responsabilidade):
```sql
UPDATE mi.artigos SET processado = FALSE
WHERE fonte_id = (SELECT id FROM mi.fontes WHERE slug = '<slug>')
  AND coletado_em >= now() - interval '7 days';
```
Só faça com o processamento operando (item 1 resolvido).

**Adicionar uma nova fonte RSS** (sem código):
1. Ache o endereço do feed (ou monte uma busca do Google News RSS filtrada pelo veículo).
2. Cadastre pela tela "Gerenciar Fontes" do Streamlit (testa o feed e gera o `slug`), ou por `INSERT` em `mi.fontes` com `tipo='rss'` e `url_rss`. Feeds com senha usam `rss_usuario` e `rss_senha`.
3. A fonte entra na coleta das 06h seguinte (a lista é lida a cada execução). Confira em `mi.execucoes_log`.

**Adicionar fonte que não é RSS (API ou raspagem):** exige código: nova classe herdando `BaseScraper` em `scrapers/`, registro em `SCRAPER_CUSTOMIZADO` em `dags/mi_coleta.py`, fonte em `mi.fontes` com `tipo` `api` ou `scraping`, e republicar as DAGs. Scrapers não escrevem SQL: passam pelos repositórios de `core/`.

**Desativar uma fonte:** `UPDATE mi.fontes SET ativa = FALSE WHERE slug = '<slug>';` ou pela tela "Gerenciar Fontes".

## 5. Recuperação de falhas

| Sintoma | O que fazer |
|---|---|
| Coleta falhou numa fonte | Veja `mi.execucoes_log`; teste o feed no navegador; desative a fonte se o veículo mudou o feed. As outras fontes não são afetadas. |
| Relatório não chegou na segunda-feira | O gatilho do relatório não filtra o dia da semana no código atual e a pasta `output/` só tem PPTX de março: confira as execuções no Airflow antes de disparar; confira `SMTP_*` e `PPTX_RECIPIENTS`. |
| Chat do Nexus responde "serviço de IA indisponível" | Cadeia `IA_*` da API sem provedor disponível ou sem cota; tente de novo e avise o responsável da API. |
| Chat do Nexus sem notícias recentes | O índice usa só artigos já resumidos; com o processamento pausado, os novos não entram. |
| Tela de Relatórios vazia com aviso | `MI_RELATORIOS_DIR` não configurada na API ou pasta inacessível. |
| IA devolve 404 de modelo | O modelo em `ANTHROPIC_MODEL` foi desativado; atualize o `.env` e republique as DAGs (o padrão do código é `claude-sonnet-5-5`). |

## 6. Rotação de chaves

Troque a chave no console do provedor, atualize a variável no `.env` do servidor (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `SMTP_PASSWORD`,
`MI_DB_PASSWORD`), reinicie o Streamlit (`sudo systemctl restart marketIntelligence`) e revogue a antiga. As DAGs releem o `.env` em cada
execução. Nunca cole chave em chat, ticket ou commit.

**Em revisão (branch `feat/mi-provedor-ia-configuravel`, ainda não mesclada):** com `GROQ_API_KEY`/`OPENROUTER_API_KEY` e
`MI_IA_PROVEDORES` (por exemplo `groq,openrouter,anthropic`), a classificação usa primeiro os provedores gratuitos. Cota diária esgotada
aparece no log como "Cota de IA esgotada"; os artigos restantes seguem para a próxima execução. O padrão sem a variável continua sendo só a Anthropic.
