"""Provas do Collector e da instrumentação do assistente em um ambiente isolado."""

import argparse
import json
import re
import time
import uuid
from datetime import datetime
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

COLLECTOR = "http://otel-collector:4318"
JAEGER = "http://jaeger:16686"
EDGE = "http://edge"
PROVIDER = "http://provider-fake:8090"
HR = "http://hr-fake:8091"
SYNTHETIC_SERVICE = "vereda-collector-privacy-probe"
APP_SERVICE = "vereda-assistant"
CPF = "000.000.000-00"
SALARY = "9.876,54"
QUESTION = "Pergunta sintética de privacidade"
ANSWER = "Resposta sintética de privacidade"
PERSONAL_QUESTION = "Qual o meu saldo de férias disponível agora?"
CONTENT_TAGS = {"app.question", "app.prompt", "app.answer", "gen_ai.input.messages"}
USAGE_FIELDS = {
    "gen_ai.usage.input_tokens": "input_tokens",
    "gen_ai.usage.output_tokens": "output_tokens",
    "gen_ai.usage.cache_read.input_tokens": "cached_tokens",
}


class CheckFailure(Exception):
    """A evidência contradiz a expectativa."""


def check(condition, message):
    if not condition:
        raise CheckFailure(message)


def request(base, path, *, body=None, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode() if body is not None else None
    with urlopen(
        Request(base + path, data=data, headers=headers), timeout=30
    ) as response:
        if response.status != 200:
            raise RuntimeError("status HTTP diferente de 200")
        raw = response.read()
        return json.loads(raw) if raw else {}


def field(key, value):
    if isinstance(value, int):
        wrapped = {"intValue": str(value)}
    else:
        wrapped = {"stringValue": value}
    return {"key": key, "value": wrapped}


def attributes(values):
    return [field(key, value) for key, value in values.items()]


def tag_map(span):
    return {tag["key"]: tag["value"] for tag in span["tags"]}


def get_traces(service):
    path = "/api/traces?" + urlencode({"service": service, "limit": 500})
    result = request(JAEGER, path)
    check(
        isinstance(result.get("data"), list) and not result.get("errors"),
        "Jaeger: resposta incompleta",
    )
    return result["data"]


def await_trace(trace_id):
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        try:
            result = request(JAEGER, f"/api/traces/{trace_id}")
            traces = result.get("data", [])
            if traces and not result.get("errors"):
                matching = [trace for trace in traces if trace["traceID"] == trace_id]
                if matching and len(matching[0]["spans"]) >= 2:
                    return matching[0]
        except HTTPError as exc:
            if exc.code != 404:
                raise
        time.sleep(0.25)
    raise RuntimeError("trace sintetico nao chegou ao Jaeger")


def span_map(trace):
    result = {span["operationName"]: span for span in trace["spans"]}
    return result


def resource_tags(trace, span):
    process = trace["processes"][span["processID"]]
    check(
        process["serviceName"] in (APP_SERVICE, SYNTHETIC_SERVICE), "serviço incorreto"
    )
    return {item["key"]: item["value"] for item in process["tags"]}


def raw_serialized(trace):
    return json.dumps(trace, ensure_ascii=False)


def synthetic_payload(environment):
    trace_id = uuid.uuid4().hex
    root_id, chat_id = (uuid.uuid4().hex[:16] for _ in range(2))
    started = time.time_ns() - 1_000_000_000
    ended = started + 500_000_000
    messages = [
        {"role": "system", "content": "Mensagem de sistema sintética"},
        {"role": "user", "content": f"{QUESTION}. CPF: {CPF}; Salário: R$ {SALARY}"},
    ]
    operational = {"app.tenant_id": "estrela", "app.origin": "model"}
    root_attributes = operational | {
        "app.question": QUESTION,
        "app.answer": ANSWER,
        "app.prompt": f"CPF: {CPF}; Salário: R$ {SALARY}",
        # Valor sintético em uma chave permitida: prova a redação também
        # quando a allowlist de produção não elimina o atributo.
        "error.type": f"Probe CPF: {CPF}; Salário: R$ {SALARY}",
    }
    genai = {
        "gen_ai.request.model": "gpt-fake-large",
        "gen_ai.usage.input_tokens": 1400,
        "gen_ai.usage.output_tokens": 25,
        "gen_ai.usage.cache_read.input_tokens": 1024,
    }
    chat_attributes = genai | {
        "gen_ai.input.messages": json.dumps(messages, ensure_ascii=False),
    }
    spans = [
        {
            "name": "ask",
            "kind": 1,
            "traceId": trace_id,
            "spanId": root_id,
            "startTimeUnixNano": str(started),
            "endTimeUnixNano": str(ended),
            "attributes": attributes(root_attributes),
        },
        {
            "name": "chat",
            "kind": 1,
            "traceId": trace_id,
            "spanId": chat_id,
            "parentSpanId": root_id,
            "startTimeUnixNano": str(started + 10),
            "endTimeUnixNano": str(ended - 10),
            "attributes": attributes(chat_attributes),
        },
    ]
    payload = {
        "resourceSpans": [
            {
                "resource": {
                    "attributes": attributes(
                        {
                            "service.name": SYNTHETIC_SERVICE,
                            "deployment.environment.name": environment,
                        }
                    )
                },
                "scopeSpans": [
                    {"scope": {"name": "inc06-collector-probe"}, "spans": spans}
                ],
            }
        ],
    }
    return trace_id, payload, operational, genai, messages


def check_synthetic(environment):
    trace_id, payload, operational, genai, messages = synthetic_payload(environment)
    response = request(COLLECTOR, "/v1/traces", body=payload)
    check(
        not int(response.get("partialSuccess", {}).get("rejectedSpans", 0)),
        "Collector rejeitou spans",
    )
    trace = await_trace(trace_id)
    spans = span_map(trace)
    check(
        set(spans) == {"ask", "chat"} and len(trace["spans"]) == 2,
        "faltam spans sintéticos",
    )
    root, chat = tag_map(spans["ask"]), tag_map(spans["chat"])
    for key, expected in operational.items():
        check(root.get(key) == expected, f"Collector perdeu atributo operacional {key}")
    for key, expected in genai.items():
        check(
            chat.get(key) == expected and type(chat[key]) is type(expected),
            f"Collector alterou {key}",
        )
    check(
        resource_tags(trace, spans["chat"]).get("deployment.environment.name")
        == environment,
        "Collector perdeu o ambiente do recurso",
    )
    raw = raw_serialized(trace)
    check(
        CPF not in raw and SALARY not in raw,
        "Collector exportou dado pessoal bruto sintético",
    )
    check(
        root.get("error.type") == "Probe CPF: [CPF]; Salário: [VALOR]",
        "Collector não mascarou valor pessoal em atributo permitido",
    )
    if environment == "production":
        check(
            not CONTENT_TAGS.intersection(root | chat),
            "Collector exportou atributo de conteúdo em produção",
        )
        check(
            QUESTION not in raw and ANSWER not in raw,
            "Collector exportou conteúdo em produção",
        )
    else:
        value = chat.get("gen_ai.input.messages")
        check(
            isinstance(value, str), "Collector descartou mensagens de desenvolvimento"
        )
        observed = json.loads(value)
        check(
            [item["role"] for item in observed] == ["system", "user"],
            "papéis das mensagens alterados",
        )
        check(
            observed[0]["content"] == messages[0]["content"],
            "mensagem de sistema alterada",
        )
        check(
            QUESTION in observed[1]["content"]
            and "CPF: [CPF]" in observed[1]["content"]
            and "Salário: [VALOR]" in observed[1]["content"],
            "Collector não preservou a mensagem com os valores redigidos",
        )
    result = {
        "scenario": "collector",
        "environment": environment,
        "trace_id": trace_id,
        "spans": len(trace["spans"]),
        "status": "PASS",
        "content": "ausente"
        if environment == "production"
        else "preservado e mascarado",
        "cpf_salary_raw": False,
        "operational_attributes": True,
        "allowed_attribute_redacted": True,
    }
    print(json.dumps(result, ensure_ascii=False))
    return result


def count_new_answers(before_ids):
    current = request(PROVIDER, "/admin/calls?last=100")
    return [
        row
        for row in current
        if row["id"] not in before_ids and row["task"] == "answer"
    ]


def await_app_trace(known, started):
    deadline = time.monotonic() + 15
    partial = False
    while time.monotonic() < deadline:
        traces = get_traces(APP_SERVICE)
        candidates = [
            t
            for t in traces
            if t["traceID"] not in known
            and any(
                s["operationName"] == "ask" and s["startTime"] >= started
                for s in t["spans"]
            )
        ]
        if len(candidates) > 1:
            raise RuntimeError("execução concorrente: mais de uma consulta nova")
        if candidates:
            partial = True
            if {"ask", "cache", "retrieval", "chat"} <= span_map(candidates[0]).keys():
                return candidates[0], traces
        time.sleep(0.25)
    if partial:
        raise CheckFailure("trace sem as etapas obrigatórias")
    raise RuntimeError("trace da consulta não chegou ao Jaeger")


def salary_values():
    return [
        request(HR, f"/tenants/{tenant}/employees/{employee}")["salary"].removeprefix(
            "R$ "
        )
        for tenant, employee in [
            ("estrela", "E001"),
            ("estrela", "E002"),
            ("boreal", "B001"),
            ("boreal", "B002"),
        ]
    ]


def check_application(environment):
    before_ids = {row["id"] for row in request(PROVIDER, "/admin/calls?last=100")}
    known = {trace["traceID"] for trace in get_traces(APP_SERVICE)}
    started = time.time_ns() // 1000
    result = request(
        EDGE, "/ask", token="tok-ana", body={"question": PERSONAL_QUESTION}
    )
    check(result["origin"] == "model", "consulta pessoal não chegou ao modelo")
    check(
        "18 dias" in result["answer"] and not result["sources"],
        "consulta pessoal divergiu da fixture autorizada",
    )
    trace, all_traces = await_app_trace(known, started)
    spans = span_map(trace)
    check(
        {"ask", "cache", "retrieval", "chat"} <= spans.keys(),
        "trace sem as etapas obrigatórias",
    )
    root, chat = spans["ask"], spans["chat"]
    check(not root["references"], "ask não é a raiz do trace")
    root_tags, chat_tags = tag_map(root), tag_map(chat)
    check(
        root_tags.get("app.tenant_id") == "estrela"
        and root_tags.get("app.origin") == "model",
        "atribuição da raiz inválida",
    )
    for name in ("cache", "retrieval", "chat"):
        check(
            any(
                ref["spanID"] == root["spanID"] and ref["refType"] == "CHILD_OF"
                for ref in spans[name]["references"]
            ),
            f"etapa {name} fora da requisição",
        )
    check(
        resource_tags(trace, chat).get("deployment.environment.name") == environment,
        "aplicação iniciada em ambiente diferente do esperado",
    )
    answers = count_new_answers(before_ids)
    check(
        len(answers) == 1 and answers[0]["status"] == 200,
        "chamada answer nova não identificada univocamente",
    )
    call = answers[0]
    check(
        chat_tags.get("gen_ai.request.model") == call["model"] == "gpt-fake-large",
        "modelo ausente ou divergente",
    )
    for attr, field_name in USAGE_FIELDS.items():
        value = chat_tags.get(attr)
        check(
            type(value) is int and value >= 0 and value == call[field_name],
            f"uso real divergente em {attr}",
        )
    raw_all = raw_serialized(all_traces)
    check(
        not re.search(r"\d{3}\.\d{3}\.\d{3}-\d{2}", raw_all), "CPF bruto na telemetria"
    )
    check(
        not any(value in raw_all for value in salary_values()),
        "valor salarial bruto na telemetria",
    )
    if environment == "production":
        for candidate in all_traces:
            for span in candidate["spans"]:
                if (
                    resource_tags(candidate, span).get("deployment.environment.name")
                    == "production"
                ):
                    check(
                        not CONTENT_TAGS.intersection(tag_map(span)),
                        "atributo de conteúdo no trace de produção",
                    )
        raw = raw_serialized(trace)
        check(
            PERSONAL_QUESTION not in raw
            and result["answer"] not in raw
            and "TASK: answer" not in raw,
            "texto da consulta ou da resposta no trace de produção",
        )
    else:
        value = chat_tags.get("gen_ai.input.messages")
        check(isinstance(value, str), "mensagens não capturadas em desenvolvimento")
        messages = json.loads(value)
        check(
            [message["role"] for message in messages] == ["system", "user"],
            "papéis de mensagem ausentes",
        )
        user = messages[1]["content"]
        check(
            PERSONAL_QUESTION in user
            and "CPF: [CPF]" in user
            and "Salário: [VALOR]" in user,
            "mensagem real ausente ou mascaramento incompleto",
        )
        date = re.search(r"Data e hora atual: (\S+)", messages[0]["content"])
        seconds = root["startTime"] / 1_000_000
        check(
            date and abs(datetime.fromisoformat(date[1]).timestamp() - seconds) < 30,
            "data e hora do modelo desatualizadas",
        )
    evidence = {
        "scenario": "application",
        "environment": environment,
        "status": "PASS",
        "trace_id": trace["traceID"],
        "spans": sorted(spans),
        "tenant": "estrela",
        "origin": "model",
        "provider_usage": {
            field_name: call[field_name] for field_name in USAGE_FIELDS.values()
        },
        "span_usage_matches_provider": True,
        "cpf_salary_raw": False,
        "content": "ausente"
        if environment == "production"
        else "preservado e mascarado",
        "date_time_current": True if environment == "development" else None,
    }
    print(json.dumps(evidence, ensure_ascii=False))
    return evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", choices=("collector", "production", "development"))
    args = parser.parse_args()
    try:
        if args.scenario == "collector":
            for environment in ("production", "development"):
                check_synthetic(environment)
        else:
            check_application(args.scenario)
    except CheckFailure as exc:
        print(f"FAIL: {exc}")
        return 1
    except Exception as exc:
        # Payloads e bodies podem conter CPF e salário: nunca imprimir a exceção original.
        print(f"ERROR: {type(exc).__name__}")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
