---
status: proposed
date: 2026-12-21
source: ../incidents/INC-06.md
---

# ADR 0005 · Limitar a captura na aplicação e mascarar dados no Collector

Nível: solução

## Contexto

No [INC-06](../incidents/INC-06.md), uma resposta de uma linha produzia um trace com o cadastro usado para obtê-la. O suporte precisa inspecionar o contexto de testes, enquanto a operação de produção precisa distinguir acertos de cache, busca e consumo de tokens.

## Opções consideradas

Capturar tudo e filtrar só na interface deixaria dados no armazenamento. Mascarar apenas no aplicativo deixaria cada instrumentação futura responsável pela mesma regra. Ao dividir captura e exportação, cada parte controla uma fronteira diferente.

## Decisão

[A aplicação](../../app/assistant/telemetry.py) captura as mensagens de sistema e usuário apenas quando `APP_ENV=development`. Ela registra tipo de erro sem a mensagem da exceção. O caminho OTLP/HTTP passa pelo [Collector](../../otel/collector.yaml) antes do Jaeger. O atributo de recurso `deployment.environment.name` carrega a mesma escolha de ambiente.

Fora de desenvolvimento, o Collector mantém uma lista restrita de atributos operacionais. Nos dois ambientes, substitui CPF formatado e valores monetários brasileiros nos atributos dos spans. O modo `propagate` interrompe a exportação do lote se a transformação falhar.

## Consequências

Valores de benefícios também ficam mascarados nos traces de desenvolvimento. O suporte deve usar dados simulados, pois o nome e outros campos livres ainda podem aparecer. A proteção cobre os formatos dos dados do laboratório. Adicionar novos formatos, eventos ou outra origem de telemetria exige revisar a política.

## Evidência

`inc06-privacidade` aguarda um trace novo e procura CPF, salários do RH e conteúdo de produção. `inc06-etapas` valida os spans e os atributos GenAI. O comando `python3 -m evals.observability` verifica as mensagens mascaradas, a hora atual e o uso do modelo em desenvolvimento.

Os [resultados históricos](../incidents/evidencias/INC-06/antes-depois.json) documentam a baseline imutável e a revisão consolidada anteriormente testada.
