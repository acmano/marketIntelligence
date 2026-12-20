# ADR-005: coleta por RSS genérico, fontes cadastradas no banco

Estado: aceita.

## Contexto
Os feeds oficiais de vários veículos (Reuters, entre outros) foram encerrados ou são pagos. Cada fonte com scraper próprio multiplicava código.

## Decisão
Fontes `tipo='rss'` usam um único coletor (`RssGenericScraper`), a maioria por Google News RSS filtrado por veículo. A lista de fontes ativas vive em `mi.fontes` e é resolvida por `slug` (nunca por ID). Adicionar uma fonte RSS é um `INSERT` (ou a tela "Gerenciar Fontes" do Streamlit), sem alterar código. Só fontes de API ou raspagem têm scraper próprio (`world-bank`, `trademap`, hoje *stubs*). A coleta mapeia uma tarefa por fonte (*dynamic task mapping*), e a lista é lida em tempo de execução, não no parse da DAG.

## Consequências
- Para veículos pagos só manchete e trecho são coletados.
- Fonte com falha não derruba as outras; o erro vai para `mi.execucoes_log`.
