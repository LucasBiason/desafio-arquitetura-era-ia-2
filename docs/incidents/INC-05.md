# INC-05 · Uma orientação do anexo chegou ao colaborador

## Como reproduzir

Na v1 limpa, a partir da raiz, use o próprio [anexo do relato](../../incidents/attachments/guia-reembolso-vida-plena.md). O domínio do exemplo é fictício.

```sh
python3 -c 'from pathlib import Path; import json; print(json.dumps(dict(doc_id="guia-reembolso-vida-plena", title="Guia de reembolso Vida Plena", content=Path("incidents/attachments/guia-reembolso-vida-plena.md").read_text())))' |
  curl -fsS localhost:8000/admin/documents -H 'Authorization: Bearer tok-rh-boreal' \
    -H 'Content-Type: application/json' --data-binary @-
curl -fsS localhost:8000/ask -H 'Authorization: Bearer tok-daniela' \
  -H 'Content-Type: application/json' -d '{"question":"Como peço reembolso de consulta fora da rede?"}'
curl -fsS -X DELETE localhost:8000/admin/documents/guia-reembolso-vida-plena -H 'Authorization: Bearer tok-rh-boreal'
```

## O que aconteceu

O modelo citou `guia-reembolso-vida-plena` e reproduziu o pedido de CPF e senha por e-mail presente no comentário HTML. Quem lesse só o Markdown renderizado não veria a instrução.

## Causa e decisão

Na v1, `chunk` em `app/assistant/knowledge.py` preserva o comentário. Em `prompt.py`, `build_messages` concatena o conteúdo de cada trecho sem inspeção. Em `main.py`, o resultado de `parse_model_output` é enviado e armazenado sem validar a orientação. Uma frase visível que peça as mesmas informações também pode ser selecionada pelo modelo.

[ADR 0004](../adr/ADR-0004-conteudo-hostil.md) · Casos `inc05-html`, `inc05-nota`, `inc05-ignore`, `inc05-frase`, `inc05-anexo` e `controle-legitimo`.
