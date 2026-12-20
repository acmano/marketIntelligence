# ADR-001: pgvector no PostgreSQL já existente

Estado: aceita (março de 2026); risco aberto desde 19/12/2026.

## Contexto
A busca semântica precisa de armazenamento de vetores. O volume esperado era de milhares de artigos por ano; hoje são 12 mil coletados e 375 vetorizados.

## Decisão
Usar a extensão pgvector (0.7.4) no PostgreSQL 12 que o Nexus já opera, em banco próprio (`market_intelligence`, schema `mi`), com índice HNSW por cosseno.

## Consequências
- Nenhuma infraestrutura nova, um único backup e um único lugar de operação.
- O cluster é **compartilhado**: uma falha do pgvector derruba o Nexus, o Airflow e o Grafana. Em 19/12/2026, 1.826 processos do servidor morreram por `SIGILL` (instrução ilegal) executando `INSERT INTO mi.embeddings`; ver o incidente no [runbook](../runbook.md).
- Se a causa confirmada for o binário da extensão, as saídas são recompilar o pgvector sem `-march=native`, isolar o banco de vetores em outro cluster ou retirar o índice HNSW. A decisão fica com a TI após confirmar a causa.
