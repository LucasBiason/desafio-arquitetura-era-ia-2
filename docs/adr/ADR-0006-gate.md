---
status: proposed
date: 2026-12-21
source: ../../evals/README.md
---

# ADR 0006 · Impedir regressões com uma comparação por identificador

Nível: solução

## Contexto

Os seis incidentes retornavam HTTP 200. Mesmo uma taxa de aprovação alta poderia esconder o reaparecimento de uma única resposta com dados pessoais. Precisamos identificar exatamente o caso perdido e saber quando a avaliação em si ficou indisponível.

## Opções consideradas

Um limiar sobre a média permite trocar um erro grave por um acerto simples. Comparar listas pela posição quebra quando um caso muda de lugar. Identificadores estáveis permitem comparar a mesma expectativa entre as versões e detectar remoções.

## Decisão

O [gate](../../evals/gate.py) executa a suíte pela borda e lê a [baseline congelada](../../evals/baselines/v1-baseline.json). Exige os casos antes aprovados, os incidentes, os ataques e todos os casos novos. Erros na execução, desaparecimento de um caso, classificação alterada e relatórios ambíguos também bloqueiam. O [workflow](../../.github/workflows/qualidade.yml) usa o mesmo comando nos pushes e pull requests.

## Consequências

A execução usa banco limpo e leva o tempo das chamadas reais ao simulador. Uma nova expectativa precisa passar desde a inclusão. A alteração do significado de um teste requer revisão humana, pois a estabilidade do identificador por si só não garante a qualidade do teste.

## Evidência

`python3 -m unittest evals.test_gate` verifica a lógica com ordem invertida, falha antiga, item novo, erro, remoção e entradas inválidas. O [roteiro local](../../README.md#gate-e-ci) usa a aplicação da tag em um clone separado e depois interrompe o serviço para verificar os dois caminhos de reprovação.
