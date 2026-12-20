# ADR-004: Streamlit no MVP, programas no Nexus

Estado: aceita; transição em curso.

## Decisão
Validar com a Assessoria no Streamlit (MKI-9) e migrar para o Nexus como programas plugáveis: `NXIMCH0010` (Chat), `NXIMNT0010` (Notícias) e `NXIMRL0010` (Relatórios), com API em `nexusApi` (`/api/v1/market-intelligence/*`, também no dispatch GraphQL/WebSocket/gRPC).

## Consequências
- Streamlit segue ativo (serviço `marketIntelligence`, porta 8501) para o que o Nexus ainda não cobre: **gestão das fontes** (ativar, desativar, cadastrar com autenticação RSS) e o **ticker financeiro**. Escrita no banco pelo Nexus é issue própria.
- O Streamlit em produção é uma cópia desatualizada do repositório; manter duas interfaces custa operação até a aposentadoria.
- O chat do Nexus não é fonte do Andon (conversa livre); notícias e relatórios são.
