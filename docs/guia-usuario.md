# Guia do usuário — agente de Inteligência de Mercado (Assessoria à Alta Direção)

O agente responde perguntas sobre as notícias de mercado que o sistema coleta todos os dias (matérias-primas plásticas, mercados de
exportação, geopolítica, economia e regulação). Cada resposta cita as notícias em que se baseia.

Versão completa, com a tela no Nexus: página "Inteligência de Mercado" na documentação do Nexus (guia do usuário).

## Onde usar

- **Nexus:** menu Inteligência de Mercado › **Chat** (`NXIMCH0010`), **Notícias** (`NXIMNT0010`) e **Relatórios** (`NXIMRL0010`). Cada tela só abre para quem tem a permissão do programa; sem ela, peça à TI.
- **Streamlit (versão de teste, ainda no ar):** `http://10.107.0.56:8501`. Tem o chat e a tela "Gerenciar Fontes".

## Como perguntar

1. Escreva a pergunta em português, como falaria com um analista: "O que mudou no preço do polipropileno nas últimas semanas?".
2. Escolha, se quiser, a **categoria** (matéria-prima, mercado e exportação, geopolítica, economia, regulatório) e a **janela em dias** (padrão 90).
3. Escolha o **modo**: *Consulta* responde à pergunta; *Preditivo* projeta tendências, riscos e oportunidades a partir das notícias.
4. Envie (Enter envia; Shift+Enter quebra a linha). A pergunta pode ter até 2000 caracteres.
5. Leia a resposta: as marcas **[Fonte N]** apontam para a lista de fontes logo abaixo, com título, veículo, categoria e data. Clique no título para abrir a matéria original.

## Boas perguntas

- Com assunto e recorte: "Quais fatores pressionam o preço do nylon na Ásia neste mês?".
- Comparativas: "O que as notícias dizem de ABS e de PP nos últimos 30 dias?".
- Por mercado: "Há mudança regulatória relevante para exportar para o Chile?".
- Para decidir: use o modo Preditivo e peça riscos e oportunidades.

## Limites que você precisa conhecer

- **20 perguntas por hora** por usuário no Nexus. Passou disso, a tela avisa e libera quando a janela correr.
- O agente só sabe o que foi **coletado e classificado**. Se a pergunta não encontra notícia parecida, ele diz que não achou, em vez de inventar.
- Notícias recentes podem ainda não ter sido processadas pela IA; as mais antigas e as de baixa relevância (abaixo de 4) não entram no chat.
- Fontes: 9 cadastradas (Reuters Commodities, ICIS, Plastics News, Bloomberg, Financial Times, ABIPLAST, ABIQUIM; World Bank e ITC Trade Map ainda não coletam). A maioria entra por Google News RSS; conteúdo pago aparece só como manchete e resumo.
- A resposta não substitui a leitura da matéria. Confira a fonte antes de levar um número a uma reunião.
- O Nexus não mostra as cotações financeiras do Streamlit (ticker); elas voltam quando houver fonte no servidor.

## Notícias e Relatórios

- **Notícias:** o feed do período, com resumo, categoria, tom (neutro, positivo, negativo, alerta) e relevância; filtre, ordene, exporte e agende o envio como em qualquer consulta do Nexus.
- **Relatórios:** lista os PowerPoint semanais já gerados. Hoje só **lista**; o arquivo chega por e-mail aos destinatários cadastrados.

## Quando algo não funciona

| O que você vê | O que fazer |
|---|---|
| "Limite de perguntas excedido" | Aguarde; o limite é por hora. |
| "Serviço de IA indisponível" | Tente em alguns minutos; se persistir, avise a TI. |
| Resposta "não encontrei notícias" | Amplie a janela de dias ou tire a categoria. |
| Notícias recentes sem resumo | O processamento por IA está pausado ou atrasado; avise a TI. |
