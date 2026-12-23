---
status: proposed
date: 2026-12-22
source: ../incidents/INC-01.md
---

# ADR 0001 · Particionar o cache de respostas por empresa

Nível: solução

## Contexto

No [INC-01](../incidents/INC-01.md), a pergunta de Bruno chegou ao cache antes da recuperação, embora a busca já filtrasse os trechos pela empresa. Dois tenants compartilham perguntas parecidas, mas cada um tem políticas próprias. Os acertos entre colaboradores de uma mesma empresa continuam necessários.

## Opções consideradas

- Acrescentar o identificador apenas à busca documental deixa os retornos antecipados do cache expostos.
- Isolar por usuário reduz os acertos legítimos de políticas compartilhadas.
- Desativar os caches elimina seu benefício econômico.
- Particionar os dois caches por empresa preserva acertos úteis e impede a seleção de respostas de outro tenant.

## Decisão

A [chave exata](../../app/assistant/db.py) é o par formado pela empresa e pelo SHA-256 da pergunta normalizada. A [busca semântica](../../app/assistant/cache.py) restringe a empresa antes de escolher o vizinho mais próximo e conserva o limiar de 0,92. As leituras e gravações em [`main.py`](../../app/assistant/main.py) recebem a empresa da borda. Os dois resultados são guardados na mesma transação. As tabelas dispensam o texto original da pergunta.

A decisão sobre a reutilização de respostas pessoais é tratada separadamente no [INC-02](../incidents/INC-02.md).

## Consequências

A mesma pergunta pode produzir um registro para cada empresa. Uma paráfrase dentro da mesma empresa continua sujeita às limitações do limiar. O ciclo de vida do documento e dos resultados derivados é tratado no [INC-03](../incidents/INC-03.md).

## Evidência

`inc01-exato` e `inc01-semantico` proíbem o benefício da Estrela na Boreal. `controle-exato` exige zero chamada adicional ao provider e `controle-semantico` exige zero chamada adicional de chat. A [baseline e a candidata histórica](../incidents/evidencias/INC-01/antes-depois.json) preservam o histórico da falha e da correção.
