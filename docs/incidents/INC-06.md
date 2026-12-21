# INC-06 · O trace de produção guardou dados pessoais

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
