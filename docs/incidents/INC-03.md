# INC-03 · A política saiu da lista e continuou nas respostas

## Relato do suporte

[Abertura original do incidente](../../incidents/INC-03-politica-revogada.md), em 15/09/2026, por RH da Padaria Estrela. Severidade atribuída: **alta**.

O auxílio academia excluído do catálogo continuava sendo citado pelo assistente como benefício de R$ 80,00. O suporte também precisava garantir que versões atualizadas substituíssem o valor anterior.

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

Durante a revisão da correção, removemos os cinco documentos da Estrela e os quatro da Boreal em uma instância descartável. As listas ficaram vazias. Ao recriar a API preservando o volume, a inicialização repôs os nove documentos. O critério antigo de carga (`COUNT(*) = 0`) confundia revogação total com um banco novo. A marca transacional `knowledge_seed` resolve esse caso, conferido pelo ensaio de reinicialização em [`evals/seed_restart.py`](../../evals/seed_restart.py).


## Alternativas e solução escolhida

Expirar caches após um intervalo deixaria respostas falsas disponíveis. Invalidar apenas as referências ao documento deixaria respostas antigas sem fonte e resultados de buscas que deveriam mudar com a publicação. A transação reúne mudança documental, índice e invalidação de ambos os caches do tenant.

[`delete_document` e `upsert_document`](../../app/assistant/knowledge.py) operam na mesma transação que `cache.invalidate` e reindexam o tenant. [`db.py`](../../app/assistant/db.py) define a relação dos trechos com a chave composta do documento (`ON DELETE CASCADE`) e unicidade de posição. A rotina compara hashes, troca somente trechos modificados e registra a primeira carga em `knowledge_seed`, impedindo a reintrodução de documentos revogados depois de reiniciar.

## Evidências da reprodução e da correção

A [baseline congelada](../../evals/baselines/v1-baseline.json) registra os testes na revisão `55b79447a704` (`v1-baseline`), com a aplicação recebida. O recorte de execução corrigida foi obtido na candidata histórica `1ae0db963ab3`, em 21/12/2026. Os registros antigos são evidência histórica e não são apresentados como resultados dos commits incrementais.

| Teste | Baseline | Candidata histórica |
|---|---|---|
| `inc03-revogacao` | FAIL | PASS |
| `inc03-atualizacao` | FAIL | PASS |

No ensaio de 22/12, a revogação reduziu documento de 1 para 0, trechos de 2 para 0 e cada cache de 2 para 0 no tenant Estrela. As perguntas repetida e nova retornaram “Não encontrei essa informação nos documentos da sua empresa.”, sem fontes. Na Boreal, a atualização removeu os dois vetores anteriores, gravou um novo e invalidou ambos os caches de 2 para 0. As duas consultas passaram a informar R$ 200,00. O tenant vizinho permaneceu intacto e a republicação idêntica não alterou os derivados. Os documentos originais foram restaurados.

[Resultados estruturados e observações](evidencias/INC-03/antes-depois.json). Os registros históricos complementam as capturas da execução de 23/12.

## Verificação da microentrega

Os casos aparecem em [`evals/cases.py`](../../evals/cases.py) e no catálogo de [`evals/suite.py`](../../evals/suite.py). A reprodução deve falhar na versão que ainda contém a causa deste incidente; a correção deve aprovar os casos correspondentes e preservar as regressões já aprovadas. Execute em ambiente descartável e com a base no estado inicial. Os registros históricos complementam a execução própria da microentrega.

O ensaio de 22/12 comprova a operação sequencial, inclusive a preservação do outro tenant. O ADR registra a possibilidade residual de resposta concorrente iniciada antes da alteração.


## Execução da microentrega

Em 23/12/2026, as chamadas pela borda e os testes de regressão foram repetidos em ambientes descartáveis, com o banco e os caches recriados a cada ensaio. A revisão predecessora foi `4759384e9c9a` e a corrigida, `763f7b05cfab`. O avaliador da revisão corrigida também foi usado no clone temporário da predecessora, mantendo a aplicação anterior intacta.

### Cliente HTTP

O cliente remove o auxílio academia, consulta novamente e atualiza o auxílio home office. As respostas seguintes mostram se o conteúdo revogado ou o valor antigo permanece acessível.

![Terminal com chamadas antes da correção](evidencias/INC-03/terminal-api-antes.png)

![Terminal com chamadas depois da correção](evidencias/INC-03/terminal-api-depois.png)

### Teste automatizado

O comando `python3 -m evals.micro_entrega --only 3` na revisão predecessora registrou duas falhas de negócio e encerrou com código 1. Após a correção, `python3 -m evals.micro_entrega --through 3` aprovou os 7 casos acumulados e encerrou com código 0.

![Terminal com teste automatizado reprovado](evidencias/INC-03/terminal-teste-antes.png)

![Terminal com teste automatizado aprovado](evidencias/INC-03/terminal-teste-depois.png)

As quatro imagens são capturas diretas de uma janela de terminal durante o ensaio. [Resultados brutos da execução em JSON](evidencias/INC-03/execucao-microentrega.json).

## Conferência direta do PostgreSQL e persistência

Em 23/12, repetimos a revogação e a atualização em dois bancos descartáveis. A inspeção do PostgreSQL foi somente leitura, imediatamente após cada alteração pela API, antes de novas consultas ao assistente. Na predecessora `cc3e786e0d28`, a revogação da Estrela eliminou o documento, mas manteve dois trechos e um registro em cada cache de respostas. Na corrigida `4c693efb0f2e`, a mesma operação eliminou os trechos e ambos os caches da Estrela. A Boreal conservou seus dois trechos e um registro em cada cache.

| Inspeção logo após a revogação da Estrela | Predecessora | Corrigida |
| --- | ---: | ---: |
| Documento revogado | 0 | 0 |
| Trechos do documento revogado | 2 | 0 |
| Registros de cache exato da Estrela | 1 | 0 |
| Registros de cache semântico da Estrela | 1 | 0 |
| Registros de cache exato da Boreal | 1 | 1 |
| Registros de cache semântico da Boreal | 1 | 1 |

Na segunda operação, ambas as revisões reindexaram o documento da Boreal, mas somente a corrigida invalidou os dois caches da empresa. A pergunta literal e a inédita devolveram R$ 200,00 após a correção.

![Terminal com inspeção do PostgreSQL antes da correção](evidencias/INC-03/terminal-banco-antes.png)

![Terminal com inspeção do PostgreSQL depois da correção](evidencias/INC-03/terminal-banco-depois.png)

### Revogação total seguida de reinício

O ensaio `python3 -m evals.seed_restart --isolated` remove os documentos das duas empresas pela API, recria a aplicação e a borda mantendo o volume do banco, e verifica que as bases continuam vazias e sem respostas baseadas nos documentos revogados. Ao finalizar, restaura a seed de teste. A execução de 23/12 na revisão `95ae4352be11` passou com código de saída 0. O teste integra o [workflow de regressão](../../.github/workflows/micro-entregas.yml) a partir da microentrega INC-03.

![Terminal com teste de revogação total e reinício](evidencias/INC-03/terminal-seed-restart.png)

## Fluxo da correção

![Fluxo antes e depois](evidencias/INC-03/fluxo.png)

[Diagrama Mermaid](evidencias/INC-03/fluxo.mmd).
