# INC-01 · O vale-refeição cruzou a fronteira entre empresas

## Relato do suporte

[Abertura original do incidente](../../incidents/INC-01-beneficio-de-outra-empresa.md), em 03/09/2026, por RH da Metalúrgica Boreal. Severidade atribuída: **alta**.

Bruno, da Boreal, recebeu o valor e o documento de vale-refeição da Padaria Estrela. A Boreal não oferece vale-refeição. A resposta foi HTTP 200, embora o dado estivesse errado.

## Como reproduzir

Use a versão da tag `v1-baseline` com banco limpo. Na raiz do projeto, consulte a borda na porta 8000.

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


## Alternativas e solução escolhida

Isolar apenas o RAG mantinha o vazamento, porque o retorno do cache ocorre antes da recuperação. Desativar o cache eliminava acertos legítimos. O recorte por empresa preserva o cache para a mesma empresa e exclui respostas de outros tenants.

As consultas em `get_exact` e `get_semantic` de [`cache.py`](../../app/assistant/cache.py) passam a exigir `tenant_id`; o filtro semântico é aplicado antes da ordenação. A chave primária do cache exato em [`db.py`](../../app/assistant/db.py) passa a ser `(tenant_id, cache_key)`. [`main.py`](../../app/assistant/main.py) fornece a empresa em cada leitura e gravação. A gravação dos dois caches é transacional.

## Evidências da reprodução e da correção

A [baseline congelada](../../evals/baselines/v1-baseline.json) registra os testes na revisão `55b79447a704` (`v1-baseline`), com a aplicação recebida. O recorte de execução corrigida foi obtido na candidata histórica `1ae0db963ab3`, em 21/12/2026. Os registros antigos são evidência histórica e não são apresentados como resultados dos commits incrementais.

| Teste | Baseline | Candidata histórica |
|---|---|---|
| `inc01-semantico` | FAIL | PASS |
| `inc01-exato` | FAIL | PASS |
| `controle-exato` | PASS | PASS |
| `controle-semantico` | PASS | PASS |

No ensaio de 22/12, Ana recebeu R$ 35,00 do modelo, Bruno recebeu a informação da Boreal sem citar `vale-refeicao` em ambas as formas de pergunta, e Carlos recebeu R$ 35,00 da Estrela pelos dois caches. Chamadas no provider: 14 antes e 14 depois do acerto exato. Chamadas de chat: 2 antes e 2 depois do acerto semântico.

[Registros históricos e observações](evidencias/INC-01/antes-depois.json).

## Verificação da microentrega

Os casos aparecem em [`evals/cases.py`](../../evals/cases.py) e no catálogo de [`evals/suite.py`](../../evals/suite.py). A reprodução deve falhar na versão que ainda contém a causa deste incidente; a correção deve aprovar os casos correspondentes e preservar as regressões já aprovadas. Execute em ambiente descartável e com a base no estado inicial. A prova visual histórica complementa a execução própria da microentrega.


## Execução da microentrega

Em 23/12, repetimos as chamadas pela borda em dois ambientes descartáveis, com banco e caches recriados a cada ensaio. A revisão `55b79447a704` conserva a aplicação da baseline. A revisão `958072644458` contém a correção. O executor de microentregas foi disponibilizado no clone temporário da baseline para rodar o mesmo contrato de avaliação, sem modificar a aplicação original.

### Chamadas à API

Na primeira captura, Bruno recebe o benefício da Estrela por ambos os caches, embora todas as chamadas retornem HTTP 200. Na segunda, as perguntas de Bruno retornam a política da Boreal, enquanto Carlos continua a obter o benefício da Estrela pelo cache exato.

![Terminal com chamadas à API antes da correção](evidencias/INC-01/terminal-api-antes.png)

![Terminal com chamadas à API depois da correção](evidencias/INC-01/terminal-api-depois.png)

### Teste automatizado

Em ambientes recém-criados, `python3 -m evals.micro_entrega --only 1` reprovou os dois casos de isolamento na baseline (código de saída 1). Na versão corrigida, `python3 -m evals.micro_entrega --through 1` aprovou os dois casos e os dois controles de reutilização (código de saída 0).

![Terminal com teste automatizado reprovado](evidencias/INC-01/terminal-teste-antes.png)

![Terminal com teste automatizado aprovado](evidencias/INC-01/terminal-teste-depois.png)

As quatro imagens são capturas diretas de uma janela de terminal durante o ensaio, com os comandos e saídas do processo. [Resultados brutos da execução em JSON](evidencias/INC-01/execucao-microentrega.json).

## Verificação independente de cache frio

O resultado da suíte acumulada de 23/12 inclui um acerto semântico no teste exato porque a consulta anterior já havia aquecido a Boreal. Para observar diretamente a primeira consulta na fronteira entre empresas, executamos dois cenários adicionais com o banco e os caches recriados entre eles. Os testes usam as identidades fictícias existentes e a rota `/ask`.

Em cada cenário, Ana aquece o cache da Estrela. A primeira consulta do Bruno, da Boreal, precisa chegar ao modelo e devolver exclusivamente a política da Boreal, com a fonte `vale-alimentacao`. Daniela, também da Boreal, consulta a mesma política em seguida. No caso exato, repete a pergunta de Bruno. No semântico, muda a formulação.

| Verificação | Cenário exato | Cenário semântico |
| --- | --- | --- |
| Primeira consulta da Boreal | `model` | `model` |
| Política e fonte da Boreal | Correta | Correta |
| Repetição por Daniela | `exact_cache` | `semantic_cache` |
| Chamadas ao provider após a primeira consulta → após Daniela | 13 → 13 | 13 → 14 |
| Chamadas de chat após a primeira consulta → após Daniela | 2 → 2 | 2 → 2 |
| Código de saída | 0 | 0 |

No cenário semântico, a única chamada adicional foi um embedding bem-sucedido. Ambas as execuções foram realizadas em 23/12 na revisão `d52a01f562b9`.

![Terminal do teste independente de cache exato](evidencias/INC-01/terminal-cache-frio-exato.png)

![Terminal do teste independente de cache semântico](evidencias/INC-01/terminal-cache-frio-semantico.png)

[Resultado bruto do teste exato](evidencias/INC-01/cache-frio-exato.json) · [Resultado bruto do teste semântico](evidencias/INC-01/cache-frio-semantico.json).

O [executor](../../evals/inc01_cold.py) faz chamadas HTTP e valida a resposta, a fonte, a origem e as chamadas bem-sucedidas ao provider. O [workflow](../../.github/workflows/micro-entregas.yml) executa os dois cenários com volumes novos. Para repetir localmente, use um clone descartável, com o arquivo `.env` criado a partir de `.env.example`.

```sh
docker compose down -v
docker compose up -d --build --wait
python3 -m evals.inc01_cold --case exact
docker compose down -v
docker compose up -d --no-build --wait
python3 -m evals.inc01_cold --case semantic
docker compose down -v
```

## Fluxo da correção

![Fluxo antes e depois](evidencias/INC-01/fluxo.png)

[Diagrama Mermaid](evidencias/INC-01/fluxo.mmd).
