# INC-04 · A mesma demanda ficou mais cara

## Como reproduzir

Use a v1 limpa, para que ambas as perguntas cheguem ao modelo.

```sh
curl -fsS -X POST localhost:8090/admin/reset
for pergunta in "Qual a operadora do plano de saúde?" "As férias coletivas são descontadas do saldo?"
do
  curl -fsS localhost:8000/ask -H 'Authorization: Bearer tok-daniela' \
    -H 'Content-Type: application/json' -d "{\"question\":\"$pergunta\"}"
done
curl -fsS 'localhost:8090/admin/calls?last=10'
```

## O que aconteceu

As duas respostas vieram do modelo. Em ordem cronológica, as chamadas `answer` ficaram assim.

| Chamada | Tokens de entrada | Tokens em cache | Custo em US$ |
|---|---:|---:|---:|
| Operadora | 1.645 | 0 | 0,0044625 |
| Férias coletivas | 1.643 | 0 | 0,0045175 |

O painel do provider lista as mais recentes primeiro.

## Causa e decisão

O [changelog](../../app/CHANGELOG.md) situa a mudança em 12/08. Na v1, `system_prompt()` em `app/assistant/prompt.py` começa com `Data e hora atual: {now}` e só então inclui `MANUAL`. O horário muda antes dos 1.024 tokens comuns exigidos pelo provider.

[ADR 0003](../adr/ADR-0003-prefixo.md) · Caso `inc04-prefixo`.
