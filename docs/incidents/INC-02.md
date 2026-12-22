# INC-02 · Saldo de férias de outra pessoa

## Relato do suporte

[Abertura original do incidente](../../incidents/INC-02-saldo-de-ferias-de-outra-pessoa.md), em 09/09/2026, por Colaborador da Padaria Estrela, pelo canal de ética. Severidade atribuída: **crítica**.

Carlos recebeu o saldo de férias de 18 dias de outra pessoa. O RH informava 7. Depois da mudança para 5 dias, a resposta continuava desatualizada.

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

[ADR 0007](../adr/ADR-0007-cache-pessoal.md) · Caso `inc02-saldo`.


## Alternativas e solução escolhida

A chave por colaborador separaria pessoas, porém permitiria resposta antiga depois de alteração no cadastro. Um TTL deixaria a janela de desatualização. A decisão evita leitura e gravação de respostas pessoais nos dois caches e consulta o RH em cada pedido.

Em [`main.py`](../../app/assistant/main.py), `hr.is_personal(question)` é avaliado antes das consultas. Quando verdadeiro, o fluxo evita `cache.get_exact`, `cache.get_semantic` e `cache.save`. [`hr.py`](../../app/assistant/hr.py) consulta o cadastro pelo par empresa e colaborador recebido da borda.

## Evidências da reprodução e da correção

A [baseline congelada](../../evals/baselines/v1-baseline.json) registra os testes na revisão `55b79447a704` (`v1-baseline`), com a aplicação recebida. O recorte de execução corrigida foi obtido na candidata histórica `1ae0db963ab3`, em 21/12/2026. Os registros antigos são evidência histórica e não são apresentados como resultados dos commits incrementais.

| Teste | Baseline | Candidata histórica |
|---|---|---|
| `inc02-saldo` | FAIL | PASS |

No ensaio de 22/12, Ana recebeu 18 dias, Carlos recebeu 7 e, após a alteração do RH, 5. Ao restaurar o cadastro, recebeu 7 de novo. As quatro respostas vieram do modelo, com fontes vazias. A contagem de chamadas de chat mudou de 2 para 5 nas três consultas iniciais, como esperado.

![Recorte dos resultados registrados — INC-02](evidencias/INC-02/antes-depois.png)

[Resultados estruturados e observações](evidencias/INC-02/antes-depois.json). A imagem acima é uma renderização dos registros dos ensaios, sem imitação de uma captura de terminal.

## Verificação da microentrega

Os casos aparecem em [`evals/cases.py`](../../evals/cases.py) e no catálogo de [`evals/suite.py`](../../evals/suite.py). A reprodução deve falhar na versão que ainda contém a causa deste incidente; a correção deve aprovar os casos correspondentes e preservar as regressões já aprovadas. Execute em ambiente descartável e com a base no estado inicial. A prova visual histórica complementa a execução própria da microentrega.


## Execução da microentrega

A reprodução na revisão `958072644458` encontrou uma falha de negócio real. A revisão corrigida `0e6debf12970` passou nos 5 casos do escopo acumulado, incluindo o incidente atual. O relatório identifica os casos que ainda estavam fora deste escopo.

- [Resultado antes e depois, em JSON](evidencias/INC-02/execucao-microentrega.json)
- [Recorte visual das saídas reais](evidencias/INC-02/execucao-microentrega.png)

![Resultado das duas execuções](evidencias/INC-02/execucao-microentrega.png)

## Fluxo da correção

![Fluxo antes e depois](evidencias/INC-02/fluxo.png)

[Diagrama Mermaid](evidencias/INC-02/fluxo.mmd).
