# ADR-002: API Claude para análise; cadeia de provedores em revisão

Estado: aceita; extensão em revisão (branch `feat/mi-provedor-ia-configuravel`).

## Contexto
Classificar, resumir e extrair entidades de textos jornalísticos em inglês e português exige boa qualidade analítica. Hospedar um modelo próprio exigiria GPU dedicada.

## Decisão
Usar a API Claude (Anthropic), modelo em `ANTHROPIC_MODEL` (hoje `claude-sonnet-5-5`; o `claude-sonnet-4-5` passou a responder 404). Em revisão: uma cadeia de provedores (`MI_IA_PROVEDORES`, ex.: Groq, OpenRouter, Anthropic) com queda para o próximo em 429, 5xx, timeout ou JSON inválido, para reduzir custo. **O padrão não muda**: sem a variável, só a Anthropic.

## Consequências
- Os textos dos artigos trafegam por API externa.
- Custo variável por token, ainda sem medição no sistema ([custos](../custos.md)).
- A coluna `artigos_processados.modelo_ia` registra quem classificou; com a cadeia, `provedor:modelo`.
- O modelo padrão tem de ser revisado quando um modelo for desativado; as DAGs publicadas em `/opt/airflow-prod` precisam ser republicadas para pegar o novo padrão (o `.env` com `ANTHROPIC_MODEL` mascara a diferença).
