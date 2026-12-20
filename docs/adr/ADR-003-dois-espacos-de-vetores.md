# ADR-003: dois espaços de vetores

Estado: aceita.

## Contexto
O pipeline do Airflow gera embeddings com a OpenAI (`text-embedding-3-small`, 1536 dimensões) em `mi.embeddings`. O Nexus já possui um modelo local de embeddings (384 dimensões) usado pelo Assistente, com cache em disco.

## Decisão
O chat do Nexus (MKI-17) **não** lê `mi.embeddings`: monta um índice em memória (até 5000 artigos de `mi.v_artigos_completos`, relevância >= 4, recarga a cada 30 minutos) com o modelo local. O Streamlit continua usando `mi.embeddings`.

## Consequências
- Vetores de modelos diferentes não se comparam; por isso os dois caminhos não se misturam.
- O chat do Nexus não depende da OpenAI nem do índice HNSW: o incidente de 19/12 não o afeta.
- Os embeddings da OpenAI só servem hoje ao Streamlit. Desligar o Streamlit permitiria aposentar `gerar_embeddings` e a tabela, junto com o risco do incidente (decisão a tomar).
- A cobertura do chat depende de a classificação por IA estar em dia: artigo sem resumo não entra no índice.
