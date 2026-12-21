# INC-01 · O vale-refeição cruzou a fronteira entre empresas

## Como reproduzir

Na [versão recebida](../../README.md), com banco limpo e a borda na porta 8000, execute na raiz do projeto.

```sh
perguntar() {
  curl -fsS localhost:8000/ask -H "Authorization: Bearer tok-$1" \
    -H "Content-Type: application/json" -d "{\"question\":\"$2\"}"
  echo
}
perguntar ana "Qual o valor do vale-refeição?"
perguntar bruno "qual é o valor do vale-refeição?"
perguntar bruno "Qual o valor do vale-refeição?"
perguntar carlos "Qual o valor do vale-refeição?"
```

## O que aconteceu

A primeira resposta veio do modelo e citou `vale-refeicao`, com R$ 35,00 por dia útil. Bruno, da Boreal, recebeu a mesma fonte e o mesmo valor duas vezes. A paráfrase veio do `semantic_cache` e a repetição literal, do `exact_cache`. Carlos, da mesma empresa de Ana, também recebeu um acerto exato. Só o último reaproveitamento era desejável.

## Causa e decisão

Na v1, `app/assistant/cache.py` calcula `exact_key(question)` só com a pergunta normalizada. Em `get_semantic`, o vizinho mais próximo sai de toda a tabela. As duas saídas antecipadas de `ask`, em `main.py`, ocorrem antes da busca que filtra a empresa.

[ADR 0001](../adr/ADR-0001-cache-de-respostas.md) · Casos `inc01-exato`, `inc01-semantico`, `controle-exato` e `controle-semantico`.
