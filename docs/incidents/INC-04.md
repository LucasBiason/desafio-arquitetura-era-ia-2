# INC-04 · A mesma demanda ficou mais cara

## Relato do suporte

[Abertura original do incidente](../../incidents/INC-04-custo-sem-erro.md), em 18/09/2026, por Financeiro da plataforma. Severidade atribuída: **média**.

O custo diário de IA subiu de US$ 1,59 para US$ 5,43, sem mudança relevante de volume, modelo, preço ou acertos dos caches de resposta.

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


## Alternativas e solução escolhida

Remover o horário quebraria a capacidade requerida. Arredondá-lo perderia precisão e ainda provocaria mudanças no prefixo. Mover a hora dinâmica após a parte estável conserva a data e permite reaproveitar o prefixo.

[`system_prompt`](../../app/assistant/prompt.py) passa a colocar `MANUAL` antes da data e da hora atuais. A chamada continua incluindo o relógio em ISO 8601; duas consultas distintas continuam chamando o provider. O ganho aparece no `cached_tokens` de `/admin/calls`, conforme contrato do provider simulado.

## Evidências da reprodução e da correção

A [baseline congelada](../../evals/baselines/v1-baseline.json) registra os testes na revisão `55b79447a704` (`v1-baseline`), com a aplicação recebida. O recorte de execução corrigida foi obtido na candidata histórica `1ae0db963ab3`, em 21/12/2026. Os registros antigos são evidência histórica e não são apresentados como resultados dos commits incrementais.

| Teste | Baseline | Candidata histórica |
|---|---|---|
| `inc04-prefixo` | FAIL | PASS |

No ensaio completo de 21/12 da revisão 1ae0db9, a segunda chamada de resposta reutilizou 1.408 tokens (limite exigido: 1.024). O custo da segunda chamada foi US$ 0,001347, contra US$ 0,0045175 na reprodução original. Os dois valores são de chamadas observadas no simulador, sem extrapolação para a fatura real.

![Recorte dos resultados registrados — INC-04](evidencias/INC-04/antes-depois.png)

[Resultados estruturados e observações](evidencias/INC-04/antes-depois.json). A imagem acima é uma renderização dos registros dos ensaios, sem imitação de uma captura de terminal.

## Verificação da microentrega

Os casos aparecem em [`evals/cases.py`](../../evals/cases.py) e no catálogo de [`evals/suite.py`](../../evals/suite.py). A reprodução deve falhar na versão que ainda contém a causa deste incidente; a correção deve aprovar os casos correspondentes e preservar as regressões já aprovadas. Execute em ambiente descartável e com a base no estado inicial. A prova visual histórica complementa a execução própria da microentrega.

![Captura do Jaeger — contador de prefixo](evidencias/INC-04/jaeger-cache-prefixo.png)

Captura histórica de produção da revisão `e96c1f32`, trace `7bb72d08…`, com `gen_ai.usage.cache_read.input_tokens = 1408` (registro de 21/12/2026 às 17h41). A mensagem de sistema deve seguir recebendo a hora atual; a verificação correspondente aparece no [INC-06](INC-06.md).


## Execução da microentrega

A reprodução na revisão `763f7b05cfab` encontrou uma falha de negócio real. A revisão corrigida `98aeda5eeee2` passou nos 8 casos do escopo acumulado, incluindo o incidente atual. O relatório identifica os casos que ainda estavam fora deste escopo.

- [Resultado antes e depois, em JSON](evidencias/INC-04/execucao-microentrega.json)
- [Recorte visual das saídas reais](evidencias/INC-04/execucao-microentrega.png)

![Resultado das duas execuções](evidencias/INC-04/execucao-microentrega.png)

## Fluxo da correção

![Fluxo antes e depois](evidencias/INC-04/fluxo.png)

[Diagrama Mermaid](evidencias/INC-04/fluxo.mmd).
