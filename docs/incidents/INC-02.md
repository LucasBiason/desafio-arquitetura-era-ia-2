# INC-02 · Saldo de férias de outra pessoa

## Como reproduzir

Em uma v1 limpa, execute os comandos na raiz do projeto. A última chamada restaura o cadastro simulado.

```sh
saldo() {
  curl -fsS localhost:8000/ask -H "Authorization: Bearer tok-$1" \
    -H 'Content-Type: application/json' -d '{"question":"Quantos dias de férias eu tenho?"}'
  echo
}
saldo ana
saldo carlos
curl -fsS localhost:8091/tenants/estrela/employees/E002 | python3 -c 'import json,sys; print(json.load(sys.stdin)["vacation_days"])'
curl -fsS -X PATCH localhost:8091/admin/tenants/estrela/employees/E002 \
  -H 'Content-Type: application/json' -d '{"vacation_days":5}' -o /dev/null
saldo carlos
curl -fsS -X POST localhost:8091/admin/reset
```

## O que aconteceu

Ana tinha 18 dias. Carlos recebeu esses 18 dias por `exact_cache`, embora o RH indicasse 7. Com o saldo alterado para 5, o assistente continuou respondendo 18.

## Causa e decisão

Em `app/assistant/main.py`, a v1 consulta os dois caches antes de `hr.is_personal(question)`. Depois grava a resposta pessoal com `put_exact` e `put_semantic` sem restrição. Incluir só o colaborador na chave ainda deixaria o saldo antigo no cache.

[ADR 0001](../adr/ADR-0001-cache-de-respostas.md) · Caso `inc02-saldo`.
