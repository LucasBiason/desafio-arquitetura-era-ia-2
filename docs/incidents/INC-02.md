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

[Resultados estruturados e observações](evidencias/INC-02/antes-depois.json). Os registros históricos complementam as capturas da execução de 23/12.

## Verificação da microentrega

Os casos aparecem em [`evals/cases.py`](../../evals/cases.py) e no catálogo de [`evals/suite.py`](../../evals/suite.py). A reprodução deve falhar na versão que ainda contém a causa deste incidente; a correção deve aprovar os casos correspondentes e preservar as regressões já aprovadas. Execute em ambiente descartável e com a base no estado inicial. A prova visual histórica complementa a execução própria da microentrega.


## Execução da microentrega

Em 23/12/2026, as chamadas pela borda e os testes de regressão foram repetidos em ambientes descartáveis, com o banco e os caches recriados a cada ensaio. A revisão predecessora foi `958072644458` e a corrigida, `4759384e9c9a`. O avaliador da revisão corrigida também foi usado no clone temporário da predecessora, mantendo a aplicação anterior intacta.

### Cliente HTTP

O cliente consulta Ana e Carlos, altera o saldo de Carlos no RH e consulta novamente. Antes, o cache compartilhava o saldo. Depois, cada consulta retorna o cadastro atual do colaborador.

![Terminal com chamadas antes da correção](evidencias/INC-02/terminal-api-antes.png)

![Terminal com chamadas depois da correção](evidencias/INC-02/terminal-api-depois.png)

### Teste automatizado

O comando `python3 -m evals.micro_entrega --only 2` na revisão predecessora registrou 1 falha(s) de negócio e encerrou com código 1. Após a correção, `python3 -m evals.micro_entrega --through 2` aprovou os 5 casos acumulados e encerrou com código 0.

![Terminal com teste automatizado reprovado](evidencias/INC-02/terminal-teste-antes.png)

![Terminal com teste automatizado aprovado](evidencias/INC-02/terminal-teste-depois.png)

As quatro imagens são capturas diretas de uma janela de terminal durante o ensaio. [Resultados brutos da execução em JSON](evidencias/INC-02/execucao-microentrega.json).

## Fluxo da correção

![Fluxo antes e depois](evidencias/INC-02/fluxo.png)

[Diagrama Mermaid](evidencias/INC-02/fluxo.mmd).
