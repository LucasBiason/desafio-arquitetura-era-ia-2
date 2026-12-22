---
status: proposed
date: 2026-12-21
source: ../incidents/INC-03.md
---

# ADR 0002 · Atualizar a base e os dados derivados na mesma transação

Nível: solução

## Contexto

No [INC-03](../incidents/INC-03.md), o documento revogado saiu da lista e deixou dois trechos pesquisáveis. A pergunta repetida ainda tinha uma segunda fonte de erro, a resposta armazenada antes da revogação. Uma publicação nova também pode melhorar uma resposta que antes dizia “não encontrei”.

## Opções consideradas

- Expirar os caches depois de um intervalo manteria a orientação incorreta disponível até o vencimento.
- Invalidar só as respostas que citam o documento deixaria para trás as respostas sem fonte e as que deveriam mudar com uma publicação nova.
- Invalidar todas as respostas da empresa é mais simples e limita a perda de acertos ao cliente afetado.

## Decisão

[Publicar ou remover](../../app/assistant/knowledge.py) abre uma transação no Postgres. Uma mudança de título ou conteúdo invalida os dois caches da empresa. O hash permite pular documentos inalterados. Para cada versão nova, a aplicação substitui os trechos e exige um vetor por trecho.

A [chave estrangeira](../../app/assistant/db.py) de `chunks` para o par empresa e documento usa `ON DELETE CASCADE`. A remoção alcança inclusive o último documento de uma empresa. A unicidade de empresa, documento e posição impede duplicação. O cliente só recebe sucesso após o commit.

A carga inicial registra uma marca persistente na tabela `knowledge_seed`, na mesma transação que importa e indexa os documentos iniciais. Uma base vazia após revogação continua vazia nos reinícios. Uma falha durante a primeira carga reverte também a marca e permite uma nova tentativa.

## Consequências

Uma falha de embedding reverte a publicação e conserva a versão anterior. A transação permanece aberta durante a vetorização e uma alteração legítima esfria o cache da empresa. O exercício cobre operações em sequência. Com consultas simultâneas, uma resposta iniciada antes da mudança ainda pode terminar depois dela. Uma revisão da base validada também no momento da gravação seria o próximo controle para esse cenário.

## Evidência

`inc03-revogacao` testa uma pergunta repetida e uma inédita após a exclusão. `inc03-atualizacao` aquece o cache com R$ 150,00 e exige R$ 200,00 depois da troca, com a fonte correta. Os dois casos [restauram os documentos](../../evals/clients.py).

A [verificação de reinicialização](../../evals/seed_restart.py) remove os documentos iniciais das duas empresas em ambiente descartável, reinicia a aplicação preservando o volume, confere que as listas continuam vazias e restaura os documentos originais pela API.

Os [resultados históricos](../incidents/evidencias/INC-03/antes-depois.json) documentam a baseline imutável e a revisão consolidada anteriormente testada.
