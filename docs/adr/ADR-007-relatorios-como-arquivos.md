# ADR-007: relatórios semanais como arquivos

Estado: aceita; pendência de produto.

## Decisão
A DAG `powerpoint` grava o `.pptx` em `output/` e envia por e-mail; não registra nada em banco. A API lista os arquivos da pasta `MI_RELATORIOS_DIR` (visível à API) e a tela `NXIMRL0010` só lista.

## Consequências
- Sem registro em banco não há histórico de envio, destinatários nem hash; baixar pelo Nexus exige decidir onde os arquivos ficam guardados (decisão do responsável do produto).
- A pasta precisa estar acessível ao processo da API e ter retenção definida.
