# Inventário de custos — Market Intelligence

Sem números inventados: as faixas abaixo são **estimativas do plano original** (README de março); o consumo real ainda não é medido.
`mi.execucoes_log.custo_usd` existe, mas nenhuma DAG preenche; as execuções registradas têm esse campo vazio.

| Fonte de custo | O que gera custo | Como monitorar | Como reduzir |
|---|---|---|---|
| API Claude (Anthropic), classificação e relatório | Tokens por artigo classificado (até 200 por execução) e por relatório | Console da Anthropic, uso por chave; no sistema, ainda não há medição | Subir `MI_SCORE_MIN_*`; reduzir `MI_MAX_ARTIGOS_POR_FONTE`; **em revisão:** cadeia Groq/OpenRouter antes do Claude (`MI_IA_PROVEDORES`) |
| API Claude, chat do Streamlit | Cada pergunta: contexto de 8 artigos + resposta | Console da Anthropic | Desativar o Streamlit quando o chat do Nexus bastar |
| OpenAI, embeddings (`text-embedding-3-small`) | Tokens de título + resumo por artigo com relevância >= 4, mais a pergunta no Streamlit | Painel da OpenAI | Subir `MI_SCORE_MIN_EMBEDDING` |
| IA do chat no Nexus | Cadeia `IA_*` da API (a mesma do Assistente); modelo de embeddings local, sem custo por chamada | Painel dos provedores da API | Limite de 20 perguntas por usuário por hora; `MI_CHAT_MAX_TOKENS` |
| Infraestrutura | Servidor, PostgreSQL e Airflow já existentes | n/a | n/a |
| E-mail | SMTP interno | n/a | n/a |

Faixa do plano (estimativa, não medição): Claude US$ 50 a 200 por mês; embeddings US$ 1 a 5 por mês.
Pendência: gravar tokens e custo por execução (`custo_usd`) para tornar este inventário mensurável.
