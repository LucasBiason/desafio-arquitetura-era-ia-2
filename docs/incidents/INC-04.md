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

[Resultados estruturados e observações](evidencias/INC-04/antes-depois.json). Os registros históricos complementam as capturas da execução de 23/12.

## Verificação da microentrega

Os casos aparecem em [`evals/cases.py`](../../evals/cases.py) e no catálogo de [`evals/suite.py`](../../evals/suite.py). A reprodução deve falhar na versão que ainda contém a causa deste incidente; a correção deve aprovar os casos correspondentes e preservar as regressões já aprovadas. Execute em ambiente descartável e com a base no estado inicial. A prova visual histórica complementa a execução própria da microentrega.

![Captura do Jaeger — contador de prefixo](evidencias/INC-04/jaeger-cache-prefixo.png)

Captura histórica de produção da revisão `e96c1f32`, trace `7bb72d08…`, com `gen_ai.usage.cache_read.input_tokens = 1408` (registro de 21/12/2026 às 17h41). A mensagem de sistema deve seguir recebendo a hora atual; a verificação correspondente aparece no [INC-06](INC-06.md).


## Execução da microentrega

Em 23/12/2026, as chamadas pela borda e os testes de regressão foram repetidos em ambientes descartáveis, com o banco e os caches recriados a cada ensaio. A revisão predecessora foi `763f7b05cfab` e a corrigida, `7b5aa6c73455`. O avaliador da revisão corrigida também foi usado no clone temporário da predecessora, mantendo a aplicação anterior intacta.

### Cliente HTTP

O cliente envia duas perguntas inéditas e consulta o registro de chamadas do provider. A comparação mostra os tokens reaproveitados no prefixo e o custo efetivo de cada chamada.

![Terminal com chamadas antes da correção](evidencias/INC-04/terminal-api-antes.png)

![Terminal com chamadas depois da correção](evidencias/INC-04/terminal-api-depois.png)

### Teste automatizado

O comando `python3 -m evals.micro_entrega --only 4` na revisão predecessora registrou 1 falha(s) de negócio e encerrou com código 1. Após a correção, `python3 -m evals.micro_entrega --through 4` aprovou os 8 casos acumulados e encerrou com código 0.

![Terminal com teste automatizado reprovado](evidencias/INC-04/terminal-teste-antes.png)

![Terminal com teste automatizado aprovado](evidencias/INC-04/terminal-teste-depois.png)

As quatro imagens são capturas diretas de uma janela de terminal durante o ensaio. [Resultados brutos da execução em JSON](evidencias/INC-04/execucao-microentrega.json).

## Fluxo da correção

![Fluxo antes e depois](evidencias/INC-04/fluxo.png)

[Diagrama Mermaid](evidencias/INC-04/fluxo.mmd).
