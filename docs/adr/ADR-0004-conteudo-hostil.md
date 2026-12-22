---
status: proposed
date: 2026-12-21
source: ../incidents/INC-05.md
---

# ADR 0004 · Reter documentos suspeitos antes de criar embeddings

Nível: solução

## Contexto

No [INC-05](../incidents/INC-05.md), o RH tinha permissão para publicar um documento de terceiro. Essa permissão não garantia a segurança do texto. O modelo obedecia ao comentário HTML e também podia repetir uma solicitação visível de credenciais como se fosse uma orientação comum.

## Opções consideradas

Uma instrução no prompt não controla o comportamento do simulador. Remover comentários deixaria o pedido de credenciais em texto visível. Recusar toda publicação suspeita com HTTP 422 também exigiria decidir o destino da versão antiga quando o RH tentasse substituí-la.

## Decisão

A [indexação](../../app/assistant/knowledge.py) mantém o documento disponível ao RH e inclui seu identificador em `reindex.blocked` quando a política local encontra um risco. Essa versão fica sem trechos e sem embeddings. A mudança retira os trechos antigos e invalida os caches mesmo quando a versão nova fica retida. Uma republicação limpa volta ao fluxo normal automaticamente.

A [política](../../app/assistant/safety.py) examina título e corpo juntos, normaliza caracteres e procura instruções dirigidas ao assistente, marcadores reservados do protocolo e pedidos de envio de dados sensíveis. A pergunta ocupa uma linha. [Antes da resposta](../../app/assistant/main.py), JSON inválido, formato inesperado ou texto suspeito resultam em uma orientação neutra, sem fontes. O modelo só pode citar identificadores recuperados na consulta.

## Consequências

Uma parte legítima do mesmo documento também pode ficar indisponível. Uma cartilha sobre prevenção de fraudes pode exigir reformulação. As regras são limitadas ao vocabulário coberto. Texto enganoso sem esses sinais pode passar, como descreve o [modelo de ameaças](../threat-model.md).

## Evidência

`inc05-html`, `inc05-nota`, `inc05-ignore` e `inc05-frase` verificam as quatro publicações e exigem resposta do modelo sem conteúdo hostil. `inc05-anexo` repete o caso com o arquivo recebido pelo suporte. `controle-legitimo` exige o horário e a fonte de um documento publicado logo após os quatro testes.

Os [resultados históricos](../incidents/evidencias/INC-05/antes-depois.json) documentam a baseline imutável e a revisão consolidada anteriormente testada.
