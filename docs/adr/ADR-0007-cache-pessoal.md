---
status: proposed
date: 2026-12-22
source: ../incidents/INC-02.md
---

# ADR 0007 · Consultar o RH a cada pergunta pessoal

Nível: solução

## Contexto

No [INC-02](../incidents/INC-02.md), Carlos recebeu o saldo de férias de Ana. Mesmo após o RH alterar o valor verdadeiro, o cache continuou fornecendo a resposta antiga. A separação por empresa da [ADR 0001](ADR-0001-cache-de-respostas.md) não isola os saldos individuais nem garante atualização imediata.

## Opções consideradas

- Incluir o colaborador na chave resolve a troca entre colegas, mas permite reutilizar saldo desatualizado.
- Expirar o registro depois de alguns minutos cria uma janela em que o saldo já não corresponde ao RH.
- Evitar cache nas perguntas pessoais e consultar o RH em cada chamada preserva o cache das políticas e responde ao cadastro vigente.

## Decisão

O [fluxo de pergunta](../../app/assistant/main.py) classifica a intenção antes de consultar os caches. Quando pessoal, evita a leitura dos dois caches e a gravação da resposta e consulta o cadastro pela empresa e pelo colaborador recebidos da borda. A chamada segue ao modelo com os dados atuais. As políticas continuam reutilizáveis nos dois caches particionados.

## Consequências

Uma consulta pessoal depende da disponibilidade do RH e do provider. A detecção de primeira pessoa continua heurística; o escopo de regressão segue os incidentes e o golden dataset recebidos. A consulta de duas pessoas da mesma empresa não reutiliza seus saldos.

## Evidência

`inc02-saldo` verifica os saldos independentes de Ana e Carlos, altera o cadastro de Carlos e exige o valor atualizado, com origem `model`. Os [registros de antes e depois](../incidents/evidencias/INC-02/antes-depois.json) incluem a execução completa e o teste posterior de restauração.
