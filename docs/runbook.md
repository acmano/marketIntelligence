# Runbook Operacional — Market Intelligence

> Guia para operação, diagnóstico e manutenção do sistema.

---

## Verificação de Saúde

### DAGs Airflow
```bash
# Ver status das últimas execuções
airflow dags list-runs -d mi_coleta --limit 5
airflow dags list-runs -d mi_processamento --limit 5
airflow dags list-runs -d mi_powerpoint --limit 5
```

### Artigos coletados hoje
```sql
SELECT f.nome, COUNT(*) as artigos_hoje
FROM mi_artigos a
JOIN mi_fontes f ON f.id = a.fonte_id
WHERE a.data_coleta >= CURRENT_DATE
GROUP BY f.nome
ORDER BY artigos_hoje DESC;
```

### Fontes com falha nas últimas 24h
```sql
SELECT fonte_id, COUNT(*) as falhas, MAX(iniciado_em) as ultima_falha
FROM mi_coletas_log
WHERE status = 'error' AND iniciado_em >= NOW() - INTERVAL '24 hours'
GROUP BY fonte_id;
```

### Custo acumulado de tokens no mês
```sql
SELECT
    ROUND(SUM(custo_tokens_usd)::numeric, 4) AS custo_total_usd,
    COUNT(*) AS execucoes
FROM mi_coletas_log
WHERE iniciado_em >= DATE_TRUNC('month', NOW());
```

---

## Procedimentos Comuns

### Reprocessar artigos de uma fonte específica
```sql
-- Marca artigos da fonte como não processados para reprocessamento
UPDATE mi_artigos
SET processado = FALSE
WHERE fonte_id = <fonte_id>
  AND data_coleta >= CURRENT_DATE - INTERVAL '7 days';
```

### Adicionar nova fonte
1. Inserir em `mi_fontes`:
```sql
INSERT INTO mi_fontes (nome, url_base, url_rss, tipo, categoria)
VALUES ('Nome da Fonte', 'https://...', 'https://.../rss', 'rss', 'petroquimica');
```
2. Criar scraper em `scrapers/nova_fonte.py` herdando `BaseScraper`
3. Adicionar ao mapa `SCRAPERS` em `dags/mi_coleta.py`
4. Reiniciar o Airflow scheduler

### Desativar fonte temporariamente
```sql
UPDATE mi_fontes SET ativa = FALSE WHERE id = <fonte_id>;
```

### Forçar re-execução da DAG de coleta
```bash
airflow dags trigger mi_coleta
```

---

## Recuperação de Falhas

### PowerPoint não foi enviado na segunda-feira
```bash
# Executar manualmente
airflow dags trigger mi_powerpoint --run-id manual_$(date +%Y%m%d)
```

### Banco de dados com muitos artigos não processados
```bash
# Verificar fila
psql -c "SELECT COUNT(*) FROM mi_artigos WHERE processado = FALSE;"

# Forçar processamento imediato
airflow dags trigger mi_processamento
```

### Extensão pgvector não está respondendo
```sql
-- Verificar se extensão está ativa
SELECT * FROM pg_extension WHERE extname = 'vector';

-- Recriar índice HNSW se necessário
REINDEX INDEX idx_mi_embeddings_hnsw;
```

---

## Rotação de Chaves de API

### Groq / OpenRouter (cadeia de IA gratuita)
1. Crie a chave no console do provedor e grave em `GROQ_API_KEY` / `OPENROUTER_API_KEY` no `.env` do servidor
2. O padrão já é `groq,openrouter` (gratuitos). Não inclua `anthropic`: é pago. O chat do agente e o PowerPoint usam a mesma cadeia
3. A DAG lê o `.env` a cada execução; não precisa reiniciar o worker
4. Lote com log "Cota de IA esgotada" = limite diário atingido; os artigos restantes são processados na próxima execução

### Embeddings (modelo local, sem chave)
- Modelo `multilingual-e5-small` (384 dim) em CPU; arquivos em `MI_EMBEDDING_CACHE_DIR` (~120 MB, baixados na 1ª execução do Hugging Face; pode-se copiar a pasta `Xenova/multilingual-e5-small` de `nexusApi/data/modelos`).
- Dependências: `pip install onnxruntime==1.16.3 'tokenizers>=0.15,<0.21' 'huggingface_hub<0.26' 'numpy<2'` no venv do Airflow E no venv do Streamlit.

### Migração 004 (vetores de 1536 para 384 dim): ordem
1. Instalar as dependências acima nos dois ambientes e conferir o modelo em `MI_EMBEDDING_CACHE_DIR`.
2. Aplicar `migrations/004_embeddings_384_e5.sql` (esvazia `mi.embeddings`, guarda cópia em `mi.embeddings_bkp_004`).
3. Definir `MI_EMBEDDING_LIMITE_EXEC=0` no `.env` e disparar a DAG `nexus.marketintelligence.processamento` (a tarefa `gerar_embeddings` regera tudo em lotes de 100; ~4,4 mil artigos levam alguns minutos em CPU). Depois voltar a 300.
4. Rodar `migrations/004_embeddings_384_e5_teste.sql`. Até a regeração o chat não acha artigos.
5. Rollback: `migrations/004_embeddings_384_e5_rollback.sql` (com o código antigo).

### Texto completo das matérias (MKI-32)
Ordem de implantação:
1. Aplicar `migrations/005_texto_completo.sql` (só cria tabelas/colunas; nada é apagado) e conferir com `005_texto_completo_teste.sql`.
2. Copiar as DAGs (`mi_coleta.py`, `mi_processamento.py`, `mi_powerpoint.py`, `mi_backfill_texto.py`) para `/opt/airflow-prod/dags/nexus/marketintelligence`
   e trocar o ramo do clone `/home/mano/projetos/datasul/marketIntelligence` (o Airflow importa `core/` dele).
3. Disparar `nexus.marketintelligence.backfill_texto` (Trigger DAG w/ config). Parâmetros: `lote` (100), `limite` (0 = todos),
   `score_min` (4; 0 = todos os artigos), `tempo_max_min` (240), `reproc_limite` (0 = todos que ganharam texto), `trechos_limite` (0 = todos).
   Pode ser disparada de novo à vontade: só pega o que falta, nunca repete paywall e respeita o máximo de tentativas.
4. Acompanhar no log da tarefa `baixar_textos` a tabela por fonte (total, com_texto, paywall, erro, pendente), ou:
```sql
SELECT status, COUNT(*) FROM mi.artigos_texto GROUP BY status;
```
Sites que bloqueiam leitores automáticos (hoje Reuters, Bloomberg, FT e Plastics News devolvem 401/403) ficam `paywall` com o
motivo (`acesso_negado_http_403`, `bloqueio_anti_robo`, ...). Para tentar de novo um site que liberou:
`DELETE FROM mi.artigos_texto WHERE dominio = 'www.exemplo.com' AND status = 'paywall';` (ação do usuário).
Rollback: `migrations/005_texto_completo_rollback.sql` (apaga os textos e trechos baixados).

## Novas fontes e séries numéricas (MKI-34)

Pré-requisito: migração 005 aplicada. Ordem:

1. No clone principal (o Airflow importa dele):
   `cd /home/mano/projetos/datasul/marketIntelligence && git fetch && git checkout feat/mki-34-novas-fontes` (contém o MKI-32).
2. `psql -h 10.107.0.56 -U postgres -d market_intelligence -v ON_ERROR_STOP=1 -1 -f /home/mano/projetos/datasul/marketIntelligence/migrations/006_novas_fontes.sql`
3. `psql -h 10.107.0.56 -U postgres -d market_intelligence -v ON_ERROR_STOP=1 -1 -f /home/mano/projetos/datasul/marketIntelligence/migrations/007_series.sql`
4. `cp /home/mano/projetos/datasul/marketIntelligence/dags/mi_series.py /opt/airflow-prod/dags/nexus/marketintelligence/series.py`
5. Disparar `nexus.marketintelligence.series_diarias` e `series_mensais` uma vez; depois `007_series_teste.sql`.
6. Reiniciar o agente Streamlit.

Falha de um provedor não impede os demais; a tarefa termina em erro com a lista. O FRED não responde a
`curl` com HTTP/2 (use `--http1.1`); o endereço do xlsx do Pink Sheet é lido da página do Banco Mundial.
