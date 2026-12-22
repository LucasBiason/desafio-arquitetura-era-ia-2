# INC-06 · O trace de produção guardou dados pessoais

## Relato do suporte

[Abertura original do incidente](../../incidents/INC-06-dados-pessoais-na-telemetria.md), em 25/09/2026, por Encarregado de dados (DPO) da Vereda RH. Severidade atribuída: **alta**.

A auditoria encontrou CPF e salário em traces de produção do Jaeger, acessíveis à equipe de engenharia e retidos por semanas. O suporte também precisava inspecionar o contexto para investigar incidentes.

## Como reproduzir

Em uma v1 limpa, execute o trecho abaixo. Ele conta as ocorrências sem exibir o conteúdo dos traces.

```sh
curl -fsS localhost:8000/ask -H 'Authorization: Bearer tok-ana' \
  -H 'Content-Type: application/json' -d '{"question":"Quantos dias de férias eu tenho?"}'
sleep 3
curl -fsS 'localhost:16686/api/traces?service=vereda-assistant&limit=500' |
  grep -oE '[0-9]{3}\.[0-9]{3}\.[0-9]{3}-[0-9]{2}|4\.850,00|3\.200,00|7\.400,00|5\.950,00' | wc -l
```

## O que aconteceu

Na reprodução conjunta dos seis incidentes, a consulta retornou 15 traces e duas ocorrências sensíveis, um CPF e um salário. Em produção, o span `ask` tinha os atributos `app.question`, `app.prompt` e `app.answer`. A própria resposta ao usuário mostrava só o saldo.

## Causa e decisão

Na v1, `employee_block` em `app/assistant/prompt.py` inclui o cadastro no contexto. Em `main.py`, `span.set_attribute("app.prompt", messages[1]["content"])` captura o contexto completo em todos os ambientes. O exportador de `telemetry.py` aponta direto para o Jaeger, sem uma segunda barreira de privacidade.

[ADR 0005](../adr/ADR-0005-telemetria.md) · Casos `inc06-privacidade` e `inc06-etapas`.


## Alternativas e solução escolhida

Filtrar apenas na interface seria tarde: os dados continuariam armazenados. Mascarar só no aplicativo deixaria novas instrumentações vulneráveis. Limitar a captura por ambiente e usar o Collector como segunda fronteira permite observabilidade por etapa com barreira de privacidade centralizada.

[`telemetry.py`](../../app/assistant/telemetry.py) centraliza a captura por ambiente e registra os atributos GenAI e spans da cadeia. [`otel/collector.yaml`](../../otel/collector.yaml) restringe atributos em produção e mascara os padrões previstos de CPF e valores monetários. O [`compose.yaml`](../../compose.yaml) direciona a exportação ao Collector antes do Jaeger. A regra de qualidade está em [`gate.py`](../../evals/gate.py).

## Evidências da reprodução e da correção

A [baseline congelada](../../evals/baselines/v1-baseline.json) registra os testes na revisão `55b79447a704` (`v1-baseline`), com a aplicação recebida. O recorte de execução corrigida foi obtido na candidata histórica `1ae0db963ab3`, em 21/12/2026. Os registros antigos são evidência histórica e não são apresentados como resultados dos commits incrementais.

| Teste | Baseline | Candidata histórica |
|---|---|---|
| `inc06-privacidade` | FAIL | PASS |
| `inc06-etapas` | Novo teste após a baseline | PASS |

Na revisão histórica de 21/12, a inspeção percorreu 18 traces em produção e 20 em desenvolvimento. Nenhuma ocorrência sensível foi encontrada em ambos. A produção omitiu conteúdo: os atributos do modelo conservaram somente dados operacionais. O desenvolvimento incluiu a mensagem enviada e a hora atual mascaradas quando aplicável. O gate completo terminou com 29 itens aprovados na revisão 1ae0db9; a execução por incidentes continua separada da verificação completa.

![Recorte dos resultados registrados — INC-06](evidencias/INC-06/antes-depois.png)

[Resultados estruturados e observações](evidencias/INC-06/antes-depois.json). A imagem acima é uma renderização dos registros dos ensaios, sem imitação de uma captura de terminal.

## Verificação da microentrega

Os casos aparecem em [`evals/cases.py`](../../evals/cases.py) e no catálogo de [`evals/suite.py`](../../evals/suite.py). A reprodução deve falhar na versão que ainda contém a causa deste incidente; a correção deve aprovar os casos correspondentes e preservar as regressões já aprovadas. Execute em ambiente descartável e com a base no estado inicial. A prova visual histórica complementa a execução própria da microentrega.

### Capturas do Jaeger

A primeira tela registra a reprodução original de 21/12/2026 às 17h26, quando o trace tinha somente o span `ask`. O painel de atributos ficou fechado para não reproduzir valores pessoais. A contagem real das ocorrências está no JSON acima.

![Jaeger na versão original](evidencias/INC-06/jaeger-baseline.png)

As duas capturas corrigidas foram obtidas no ensaio de 21/12/2026 às 17h41 da revisão `e96c1f32`. Em produção, o trace `7bb72d08…` subdivide o fluxo e apresenta métricas de tokens. Em desenvolvimento, o trace `44403a55…` inclui o span de chat e a presença do atributo com as mensagens, sem expor o cadastro nesta captura. A revisão histórica posterior `1ae0db9` tem evidência independente no JSON acima.

![Jaeger corrigido em produção](evidencias/INC-06/jaeger-producao.png)

![Jaeger corrigido em desenvolvimento](evidencias/INC-06/jaeger-desenvolvimento.png)


## Execução da microentrega

A reprodução na revisão `d90564c30a69` encontrou uma falha de negócio real. A revisão corrigida `4c2f16ab1140` passou nos 16 casos do escopo acumulado, incluindo o incidente atual. O relatório identifica os casos que ainda estavam fora deste escopo.

- [Resultado antes e depois, em JSON](evidencias/INC-06/execucao-microentrega.json)
- [Recorte visual das saídas reais](evidencias/INC-06/execucao-microentrega.png)

![Resultado das duas execuções](evidencias/INC-06/execucao-microentrega.png)

## Fluxo da correção

![Fluxo antes e depois](evidencias/INC-06/fluxo.png)

[Diagrama Mermaid](evidencias/INC-06/fluxo.mmd).

## Gate integral e verificações adicionais

A revisão corrigida aprovou 29/29 casos do gate integral, o mascaramento em desenvolvimento e a revogação total após reiniciar o serviço. [Resultado JSON](evidencias/INC-06/gate-integral.json).
