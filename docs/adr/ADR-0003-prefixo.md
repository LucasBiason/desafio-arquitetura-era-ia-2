---
status: proposed
date: 2026-12-21
source: ../incidents/INC-04.md
---

# ADR 0003 · Colocar o relógio depois das instruções estáveis

Nível: software

## Contexto

A mudança de 12/08 colocou a hora no começo de cada chamada. No [INC-04](../incidents/INC-04.md), duas entradas com mais de 1.600 tokens cada tiveram zero tokens reaproveitados. O [provider](../../provider-fake/README.md) procura um prefixo idêntico de pelo menos 1.024 tokens e arredonda o trecho aproveitado em blocos de 128.

## Opções consideradas

Remover o horário perderia uma capacidade pedida pelo produto. Arredondar o relógio sacrificaria precisão e voltaria a interromper o prefixo sempre que o período mudasse. Mover a informação dinâmica mantém o relógio atualizado e permite reutilizar as instruções estáveis.

## Decisão

Em [system_prompt](../../app/assistant/prompt.py), o manual abre a mensagem de sistema. A data e a hora de Brasília em ISO 8601 são calculadas a cada chamada e entram depois do manual. A mensagem seguinte contém pergunta, empresa e contexto.

## Consequências

O provider continua recebendo duas chamadas de chat quando as perguntas são diferentes. A economia vem da parcela reaproveitada da entrada. Alterações no começo do manual, troca do modelo ou expiração da janela do provider reduzem o benefício.

## Evidência

`inc04-prefixo` limpa o histórico, exige duas respostas do modelo e lê a chamada `answer` mais recente. Na execução local, a segunda chamada leu 1.408 tokens do cache. O contrato exige pelo menos 1.024. Em desenvolvimento, [o teste de telemetria](../../evals/observability.py) confere o horário da mensagem em relação ao início do trace.

Os [resultados históricos](../incidents/evidencias/INC-04/antes-depois.json) documentam a baseline imutável e a revisão consolidada anteriormente testada.
