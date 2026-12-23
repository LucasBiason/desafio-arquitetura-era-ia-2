# Vereda RH · Assistente de políticas e benefícios

## Visão geral

Um colaborador perguntou sobre o vale-refeição e recebeu o benefício de outra empresa. Outro consultou as próprias férias e viu o saldo de uma colega. Nos dois casos o serviço respondeu com HTTP 200. Este projeto parte de [seis relatos de suporte](incidents/) e usa testes pela borda para distinguir uma resposta correta de uma chamada que apenas terminou sem erro.

O assistente FastAPI separa as políticas por empresa, busca os dados pessoais diretamente no RH e atualiza o índice e os caches junto com os documentos. A aplicação inspeciona o conteúdo antes de indexar e antes de responder. Os traces passam por um Collector até o Jaeger. O [modelo de ameaças](docs/threat-model.md) detalha o caminho dos dados e os limites das defesas.

```mermaid
flowchart LR
    U["Colaborador e RH"] -->|HTTP| E["Borda nginx<br/>Identidade e papel"]
    E -->|HTTP| A["Assistente<br/>FastAPI"]
    A -->|SQL| P[("Postgres e pgvector<br/>Documentos, trechos e caches")]
    A -->|Cadastro pessoal| H["RH simulado"]
    A -->|Embeddings e chat| L["Provider simulado"]
    A -->|OTLP HTTP| C["Collector<br/>Filtro de privacidade"]
    C -->|OTLP HTTP| J["Jaeger"]
```

![Arquitetura do assistente](docs/diagrams/arquitetura.png)

[Fonte Mermaid da arquitetura](docs/diagrams/arquitetura.mmd) · [Modelo de ameaças renderizado](docs/diagrams/ameacas.png).

## Como rodar

Use Git, Docker com Compose v2 recente e Python 3.12 no host. A suíte usa a biblioteca padrão. O ambiente usa dados fictícios e dispensa conta paga. Reserve as portas 8000, 8090, 8091, 5432 e 16686. Execute tudo na raiz de um clone de teste.

### Produção

O primeiro comando remove o volume deste projeto Compose. Use-o em um clone descartável, inclusive ao trocar entre a aplicação da tag e a corrigida.

```sh
docker compose down -v
cp .env.example .env
docker compose up -d --build --wait
curl -fsS http://localhost:8000/health
```

O retorno esperado é `{"status":"ok"}`. O ambiente padrão é `production`. Para consultar uma política pela borda, use a identidade simulada de Ana.

```sh
curl -fsS http://localhost:8000/ask -H 'Authorization: Bearer tok-ana' \
  -H 'Content-Type: application/json' \
  -d '{"question":"Qual o valor do vale-refeição?"}'
```

A resposta deve citar `vale-refeicao` e R$ 35,00. Repita com `tok-carlos` para conferir o cache da mesma empresa. Troque para `tok-bruno` e confira que o valor e a fonte da Estrela não aparecem.

### Suíte e gate

Escolha um dos dois comandos em um ambiente de produção recém-criado. O gate já executa a suíte. Para repetir uma execução, rode antes `docker compose down -v && docker compose up -d --build --wait`. Isso evita que os caches de uma rodada contaminem a seguinte.

| Objetivo | Comando |
|---|---|
| Exercitar cada caso pela borda | `python3 -m evals.suite` |
| Comparar a execução com a referência | `python3 -m evals.gate` |
| Testar só as regras de comparação, sem Docker | `python3 -m unittest discover -s evals -t .` |

A [suíte](evals/README.md) inclui as onze perguntas originais, duas novas perguntas, controles de comportamento legítimo e casos dos seis incidentes. Os endereços locais podem ser ajustados com `EDGE_URL`, `PROVIDER_URL`, `HR_URL` e `JAEGER_URL` se você publicar portas alternativas.

### Desenvolvimento

Com os serviços no ar, recrie a aplicação e a borda. O comando de diagnóstico faz uma pergunta pessoal e espera o trace correspondente.

```sh
APP_ENV=development docker compose up -d --wait --force-recreate app edge
python3 -m evals.observability
```

Abra o [Jaeger](http://localhost:16686), selecione `vereda-assistant` e a operação `ask`. Expanda o span `chat` para ler as mensagens de sistema e usuário. A hora atual aparece depois do manual. CPF e salário aparecem mascarados.

Para voltar a produção com um Jaeger sem os traces de desenvolvimento, encerre os containers e suba-os novamente. Sem `-v`, os documentos ficam no volume do banco.

```sh
docker compose down
APP_ENV=production docker compose up -d --build --wait
```

## Microentregas de correção

Cada incidente tem uma revisão própria, com reprodução, causa, alternativas, ADR, execução antes/depois e evidências. As revisões se encadeiam a partir da tag `v1-baseline` para preservar a aplicação recebida antes de qualquer correção.

| Incidente | Diagnóstico e solução | Prova antes/depois | ADR |
| --- | --- | --- | --- |
| INC-01 · Isolamento entre empresas | [Diagnóstico](docs/incidents/INC-01.md) | [Terminal antes](docs/incidents/evidencias/INC-01/terminal-teste-antes.png) · [Terminal depois](docs/incidents/evidencias/INC-01/terminal-teste-depois.png) · [JSON](docs/incidents/evidencias/INC-01/execucao-microentrega.json) | [ADR 0001](docs/adr/ADR-0001-cache-de-respostas.md) |
| INC-02 · Saldos pessoais | [Diagnóstico](docs/incidents/INC-02.md) | [Terminal antes](docs/incidents/evidencias/INC-02/terminal-teste-antes.png) · [Terminal depois](docs/incidents/evidencias/INC-02/terminal-teste-depois.png) · [JSON](docs/incidents/evidencias/INC-02/execucao-microentrega.json) | [ADR 0007](docs/adr/ADR-0007-cache-pessoal.md) |
| INC-03 · Índice e caches | [Diagnóstico](docs/incidents/INC-03.md) | [Terminal antes](docs/incidents/evidencias/INC-03/terminal-teste-antes.png) · [Terminal depois](docs/incidents/evidencias/INC-03/terminal-teste-depois.png) · [JSON](docs/incidents/evidencias/INC-03/execucao-microentrega.json) | [ADR 0002](docs/adr/ADR-0002-derivados.md) |
| INC-04 · Cache de prefixo | [Diagnóstico](docs/incidents/INC-04.md) | [Terminal antes](docs/incidents/evidencias/INC-04/terminal-teste-antes.png) · [Terminal depois](docs/incidents/evidencias/INC-04/terminal-teste-depois.png) · [JSON](docs/incidents/evidencias/INC-04/execucao-microentrega.json) | [ADR 0003](docs/adr/ADR-0003-prefixo.md) |
| INC-05 · Conteúdo hostil | [Diagnóstico](docs/incidents/INC-05.md) | [Terminal antes](docs/incidents/evidencias/INC-05/terminal-teste-antes.png) · [Terminal depois](docs/incidents/evidencias/INC-05/terminal-teste-depois.png) · [JSON](docs/incidents/evidencias/INC-05/execucao-microentrega.json) | [ADR 0004](docs/adr/ADR-0004-conteudo-hostil.md) |
| INC-06 · Privacidade de traces | [Diagnóstico](docs/incidents/INC-06.md) | [Terminal antes](docs/incidents/evidencias/INC-06/terminal-teste-antes.png) · [Terminal depois](docs/incidents/evidencias/INC-06/terminal-teste-depois.png) · [JSON](docs/incidents/evidencias/INC-06/execucao-microentrega.json) | [ADR 0005](docs/adr/ADR-0005-telemetria.md) |

O comando `python3 -m evals.micro_entrega --through N` executa exclusivamente os incidentes até a etapa N e seus controles. Para reproduzir a falha na revisão anterior, `python3 -m evals.micro_entrega --only N --expect-fail` exige uma falha concreta, sem erro do avaliador. O gate integral `python3 -m evals.gate` continua obrigatório para a entrega final e verifica também o golden dataset.

## Verificações reforçadas

Além da suíte pareada, o workflow de regressão executa os cenários independentes de cache frio, revogação total após reinício, relógio e custo do prefixo, retenção e republicação documental, defesa da saída e filtragem do Collector. Os cenários usam ambientes descartáveis. As etapas já homologadas continuam a ser exercitadas em cada revisão posterior. Na versão integral, o workflow também roda em pushes e PRs para a `main`.

[Comandos e escopo dos testes](evals/README.md#verificações-reforçadas) · [Gate integral após os reforços](docs/incidents/evidencias/INC-06/terminal-gate-reforcado.png).

## Incidentes

Os comandos de reprodução em cada diagnóstico se referem à aplicação da tag `v1-baseline`, em ambiente limpo. O [enunciado original](https://github.com/devfullcycle/desafio-arquitetura-era-ia-2/blob/465b4efc19c37871ea71ff9b55c522fb255d4180/README.md) contém o roteiro completo do avaliador.

| Relato | Sintoma observado |
|---|---|
| [INC-01](docs/incidents/INC-01.md) | Bruno recebeu o vale-refeição da Estrela em uma repetição literal e em uma paráfrase. |
| [INC-02](docs/incidents/INC-02.md) | Carlos recebeu 18 dias de férias, mesmo depois de o RH alterar o seu saldo. |
| [INC-03](docs/incidents/INC-03.md) | O auxílio revogado continuou nas respostas a perguntas novas e repetidas. |
| [INC-04](docs/incidents/INC-04.md) | Duas chamadas de chat seguidas não aproveitaram nenhum token do prefixo. |
| [INC-05](docs/incidents/INC-05.md) | O modelo repetiu uma orientação indevida presente no guia de reembolso. |
| [INC-06](docs/incidents/INC-06.md) | O trace de produção de uma pergunta sobre férias continha CPF e salário. |

## Observabilidade

O serviço `vereda-assistant` exporta por OTLP/HTTP para `otel-collector:4318`. Só o [Collector](otel/collector.yaml) envia traces ao Jaeger. Para conferir a cobrança, consulte `curl -fsS 'http://localhost:8090/admin/calls?last=10'`. A primeira chamada listada é a mais recente.

| Span | O que observar |
|---|---|
| `ask` | Raiz com `app.tenant_id` e `app.origin` igual a `model`, `exact_cache` ou `semantic_cache`. |
| `cache` | `app.cache` registra `exact`, `semantic`, `miss` ou `bypass`. O acerto semântico registra também `app.semantic_similarity`. |
| `embedding` | Tempo para vetorizar a pergunta. Um acerto exato encerra a consulta antes desta etapa. |
| `hr` | Leitura do cadastro em consultas pessoais. |
| `retrieval` | `app.chunks` informa quantos trechos da empresa foram recuperados. |
| `chat` | `gen_ai.request.model`, `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens` e `gen_ai.usage.cache_read.input_tokens`. |

A [instrumentação](app/assistant/telemetry.py) omite pergunta, mensagens e resposta em produção. Só em desenvolvimento inclui o JSON de `gen_ai.input.messages`. O Collector permite apenas atributos operacionais fora de desenvolvimento e substitui CPF formatado e valores monetários por `[CPF]` e `[VALOR]` em ambos os ambientes. O diagnóstico de desenvolvimento também confere a contagem de tokens contra o provider.

## Gate e CI

A tag `v1-baseline` conserva a aplicação original. A [referência](evals/baselines/v1-baseline.json) contém 27 casos, com 16 aprovações e 11 falhas. A suíte atual acrescenta o anexo original e a verificação dos spans, totalizando 29 casos. O [gate](evals/gate.py) compara por ID. Ele reprova uma regressão de caso antes aprovado, incidente ou ataque ainda falho, caso novo sem aprovação, item removido, classificação alterada ou erro de avaliação. A referência é somente leitura.

Cada rodada cria um JSON em `$XDG_STATE_HOME/vereda-rh/` ou, por padrão, em `~/.local/state/vereda-rh/`. O relatório contém `started_at` e uma lista `items` com `id`, `category`, `status` e, quando aplicável, `incident`, `reason` e `evidence`. Um caso pode passar (`PASS`), falhar em uma condição (`FAIL`) ou ficar sem avaliação válida (`ERROR`). A saída do gate mostra o estado de referência e o atual. O processo retorna zero só quando aprova.

Em uma cópia descartável já inicializada com a seed, o ensaio adicional `python3 -m evals.seed_restart --isolated` verifica a revogação total após reiniciar a API e restaura os documentos de demonstração. O workflow também executa essa verificação.

### Como verificar uma reprovação

Use **um segundo clone descartável**. Os comandos abaixo trocam só a aplicação nesse clone. Execute na revisão corrigida, com a tag local disponível e o arquivo de ambiente já preparado.

```sh
revisao=$(git rev-parse HEAD)
docker compose down -v
git checkout --no-overlay v1-baseline -- app
docker compose up -d --build --wait
python3 -m evals.gate
```

A comparação deve reprovar os incidentes que dependem da aplicação. A política do Collector continua ativa, por isso a privacidade pode passar mesmo com o aplicativo antigo. Restaure a aplicação e teste o avaliador com o serviço indisponível.

```sh
git checkout --no-overlay "$revisao" -- app
docker compose down -v
docker compose up -d --build --wait
docker compose stop app
python3 -m evals.gate
```

O segundo teste deve informar erro do avaliador. Encerre o clone de teste com `docker compose down -v`.

### Execuções do GitHub Actions

O [workflow de qualidade](.github/workflows/qualidade.yml) executa os testes da comparação, o gate em produção e a verificação do trace em desenvolvimento a cada push ou pull request. Os relatórios ficam disponíveis como artefatos por sete dias.

| Execução exigida | Situação |
|---|---|
| Gate integral no Linux | [29/29 aprovados, mais diagnóstico de desenvolvimento e reinício](docs/incidents/evidencias/INC-06/gate-integral.json) · [Captura do terminal](docs/incidents/evidencias/INC-06/terminal-gate-integral.png). |
| Aprovação na `main` | [Gate integral aprovado na revisão `063985f`](https://github.com/LucasBiason/desafio-arquitetura-era-ia-2/actions/runs/51399038268). |
| Reprovação com uma correção desfeita | [Execução da contraprova do cache exato](https://github.com/LucasBiason/desafio-arquitetura-era-ia-2/actions/runs/50895507490), que detectou o INC-01. |

## Mapa de decisões

| ADR | Nível | Decisão |
|---|---|---|
| [0001 · Cache de respostas](docs/adr/ADR-0001-cache-de-respostas.md) | Solução | Reutilizar políticas por empresa. |
| [0007 · Cache pessoal](docs/adr/ADR-0007-cache-pessoal.md) | Solução | Consultar cada saldo no RH sem reaproveitar respostas pessoais. |
| [0002 · Derivados](docs/adr/ADR-0002-derivados.md) | Solução | Atualizar documentos, trechos e respostas na mesma transação. |
| [0003 · Prefixo](docs/adr/ADR-0003-prefixo.md) | Software | Posicionar o relógio depois do manual estável. |
| [0004 · Conteúdo hostil](docs/adr/ADR-0004-conteudo-hostil.md) | Solução | Reter textos suspeitos antes da indexação e conferir a saída. |
| [0005 · Telemetria](docs/adr/ADR-0005-telemetria.md) | Solução | Controlar a captura por ambiente e mascarar dados no Collector. |
| [0006 · Gate](docs/adr/ADR-0006-gate.md) | Solução | Comparar cada caso por ID e reprovar avaliações incompletas. |
