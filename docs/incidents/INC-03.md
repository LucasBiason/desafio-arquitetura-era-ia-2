# INC-03 · A política saiu da lista e continuou nas respostas

## Como reproduzir

Use a v1 limpa em ambiente descartável. O teste remove um documento e substitui outro.

```sh
perguntar() {
  curl -fsS localhost:8000/ask -H "Authorization: Bearer tok-$1" \
    -H 'Content-Type: application/json' -d "{\"question\":\"$2\"}"
  echo
}
perguntar ana "Qual o valor do auxílio academia?"
curl -fsS -X DELETE localhost:8000/admin/documents/auxilio-academia -H 'Authorization: Bearer tok-rh-estrela'
curl -fsS localhost:8000/admin/documents -H 'Authorization: Bearer tok-rh-estrela'
perguntar carlos "Qual o valor do auxílio academia?"
perguntar ana "Como funciona o auxílio academia da empresa?"
docker compose exec -T postgres psql -U vereda -d vereda -c "SELECT count(*) FROM chunks WHERE tenant_id='estrela' AND doc_id='auxilio-academia'"
perguntar bruno "Qual o valor do auxílio home office?"
curl -fsS localhost:8000/admin/documents -H 'Authorization: Bearer tok-rh-boreal' \
  -H 'Content-Type: application/json' \
  -d '{"doc_id":"home-office","title":"Trabalho híbrido","content":"## Auxílio home office\nO auxílio home office é de R$ 200,00 por mês para quem trabalha em regime híbrido."}'
perguntar daniela "Qual o valor do auxílio home office?"
```

## O que aconteceu

O DELETE retirou o benefício da lista, mas sobraram dois trechos no banco. A pergunta repetida voltou do `exact_cache` e a pergunta nova, do `model`. Ambas citaram `auxilio-academia` e R$ 80,00. Na Boreal, o POST reindexou `home-office`, mas o cache exato ainda devolveu R$ 150,00 após a mudança para R$ 200,00.

## Causa e decisão

Em `app/assistant/knowledge.py`, o laço `for doc_id, title, content, doc_hash in documents` da v1 só visita documentos presentes. O DELETE de trechos dentro desse laço nunca alcança os revogados. A atualização e a remoção também deixam os caches de respostas intactos.

[ADR 0002](../adr/ADR-0002-derivados.md) · Casos `inc03-revogacao` e `inc03-atualizacao`.

Durante a revisão da correção, removemos os cinco documentos da Estrela e os quatro da Boreal em uma instância descartável. As listas ficaram vazias. Ao recriar a API preservando o volume, a inicialização repôs os nove documentos. O critério antigo de carga (`COUNT(*) = 0`) confundia revogação total com um banco novo. A marca transacional `knowledge_seed` resolve esse caso, conferido pelo ensaio de reinicialização descrito no README.
