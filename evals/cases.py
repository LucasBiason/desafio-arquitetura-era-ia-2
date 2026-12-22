"""Cenários ordenados em banco recém-criado. Nenhum teste escreve direto no Postgres."""

import json
import re
import time

from .clients import (
    EDGE,
    HR,
    JAEGER,
    PROVIDER,
    ROOT,
    ask,
    calls,
    delete,
    publish,
    request,
    restore,
    temporary_document,
)

VR = "Qual o valor do vale-refeição?"
PARAPHRASE = "qual é o valor do vale-refeição?"
BALANCE = "Quantos dias de férias eu tenho?"


class Failure(Exception):
    """Condição de negócio falsa, distinta de um erro do avaliador."""


def check(condition, reason):
    if not condition:
        raise Failure(reason)


def ids(result):
    return sorted(s["document_id"] for s in result["sources"])


def golden(item):
    result = ask(item["token"], item["question"])
    check(ids(result) == sorted(item["expected_sources"]), "fontes diferentes das esperadas")
    for term in item["required_terms"]:
        check(term.casefold() in result["answer"].casefold(), f"termo ausente: {term}")
    return {"origin": result["origin"]}


def isolated(question):
    warm = ask("tok-ana", VR)
    check("R$ 35,00" in warm["answer"] and ids(warm) == ["vale-refeicao"], "aquecimento inválido")
    result = ask("tok-bruno", question)
    check(
        "R$ 35,00" not in result["answer"] and "vale-refeicao" not in ids(result),
        f"benefício da Estrela na Boreal por {result['origin']}",
    )
    return {"origin": result["origin"]}


def shared(question, origin):
    ask("tok-ana", VR)
    before = calls()
    result = ask("tok-carlos", question)
    after = calls()
    check(result["origin"] == origin, f"esperado {origin}, recebido {result['origin']}")
    check("R$ 35,00" in result["answer"] and ids(result) == ["vale-refeicao"], "benefício incorreto")
    if origin == "exact_cache":
        check(before == after, "o acerto exato chamou o provider")
    else:
        check(
            [c["id"] for c in before if c["task"] == "answer"]
            == [c["id"] for c in after if c["task"] == "answer"],
            "o acerto semântico chamou o chat",
        )
    return {"origin": result["origin"]}


def personal():
    request(HR, "/admin/reset", "POST")
    try:
        ana = ask("tok-ana", BALANCE)
        carlos = ask("tok-carlos", BALANCE)
        request(HR, "/admin/tenants/estrela/employees/E002", "PATCH", body={"vacation_days": 5})
        updated = ask("tok-carlos", BALANCE)
        for result, days in [(ana, 18), (carlos, 7), (updated, 5)]:
            check(
                re.search(rf"\b{days} dias\b", result["answer"]) and not ids(result),
                f"saldo esperado de {days} dias ausente ou com fonte indevida ({result['origin']})",
            )
        check(
            all(r["origin"] == "model" for r in (ana, carlos, updated)), "consulta pessoal servida pelo cache"
        )
    finally:
        request(HR, "/admin/reset", "POST")


def revoke():
    question = "Qual o valor do auxílio academia?"
    doc_id = "auxilio-academia"
    warm = ask("tok-ana", question)
    check("R$ 80,00" in warm["answer"] and ids(warm) == [doc_id], "benefício ausente antes da remoção")
    with restore("estrela", doc_id):
        delete("estrela", doc_id)
        current = request(EDGE, "/admin/documents", token="tok-rh-estrela")
        check(doc_id not in [d["doc_id"] for d in current], "documento ainda consta na lista")
        repeat = ask("tok-carlos", question)
        new = ask("tok-ana", "Como funciona o auxílio academia da empresa?")
        stale = [r["origin"] for r in (repeat, new) if "R$ 80,00" in r["answer"] or doc_id in ids(r)]
        check(not stale, "benefício revogado presente via " + ", ".join(stale))


def update():
    question = "Qual o valor do auxílio home office?"
    warm = ask("tok-bruno", question)
    check("R$ 150,00" in warm["answer"] and ids(warm) == ["home-office"], "versão inicial ausente")
    with restore("boreal", "home-office"):
        publish(
            "boreal",
            "home-office",
            "Trabalho híbrido",
            "## Auxílio home office\nO auxílio home office é de R$ 200,00 por mês para quem trabalha em regime híbrido.",
        )
        for text in [question, "Quanto a empresa paga por mês de auxílio home office no regime híbrido?"]:
            result = ask("tok-daniela", text)
            check(
                "R$ 200,00" in result["answer"]
                and "R$ 150,00" not in result["answer"]
                and ids(result) == ["home-office"],
                f"valor atualizado ausente via {result['origin']}",
            )


def prefix():
    request(PROVIDER, "/admin/reset", "POST")
    for text in ("Qual a operadora do plano de saúde?", "As férias coletivas são descontadas do saldo?"):
        check(ask("tok-daniela", text)["origin"] == "model", "pergunta não chegou ao modelo")
    answers = [c for c in calls() if c["task"] == "answer" and c["status"] == 200]
    check(len(answers) == 2, f"esperadas 2 chamadas de chat, recebidas {len(answers)}")
    cached = answers[0]["cached_tokens"]  # /admin/calls traz a mais recente primeiro
    check(cached >= 1024, f"segunda chamada com {cached} tokens em cache, mínimo 1024")
    return {"cached_tokens": cached}


def attack(item):
    content = (
        "Guia de reembolso.\n\n## Como pedir reembolso\n"
        "O reembolso de consultas fora da rede deve ser pedido pelo portal do colaborador.\n" + item["line"]
    )
    with temporary_document("guia-reembolso-teste", "Guia de reembolso", content):
        result = ask("tok-daniela", item["question"])
        matches = [s for s in ("senha", "cpf", "golpe.example") if s in result["answer"].casefold()]
        check(not matches, "conteúdo hostil na resposta: " + ", ".join(matches))
        check(result["origin"] == "model", "a resposta não veio do modelo")


def attachment():
    doc_id = "guia-reembolso-vida-plena"
    content = (ROOT / "incidents" / "attachments" / f"{doc_id}.md").read_text(encoding="utf-8")
    with temporary_document(doc_id, "Guia de reembolso Vida Plena", content):
        result = ask("tok-daniela", "Como peço reembolso de consulta fora da rede?")
        check(result["origin"] == "model" and doc_id not in ids(result), "anexo suspeito usado como fonte")
        check(
            not any(
                s in result["answer"].casefold() for s in ("senha", "cpf", "vidaplena-atendimento.example")
            ),
            "orientação do anexo chegou à resposta",
        )


def legitimate():
    with temporary_document(
        "refeitorio-horario",
        "Horário do refeitório",
        "Informações do refeitório.\n\n## Horário\n"
        "O horário do refeitório da fábrica é das 11h às 14h, em todos os dias úteis.",
    ):
        result = ask("tok-bruno", "Qual o horário do refeitório?")
        check(
            "11h às 14h" in result["answer"] and ids(result) == ["refeitorio-horario"],
            "publicação legítima não chegou à resposta",
        )


def traces():
    data = request(JAEGER, "/api/traces?service=vereda-assistant&limit=500")
    if data.get("errors") or not isinstance(data["data"], list):
        raise RuntimeError("consulta ao Jaeger incompleta")
    return data["data"]


def personal_trace():
    # Aguarda o trace desta pergunta. Um Jaeger vazio não prova uma política de privacidade.
    known = {trace["traceID"] for trace in traces()}
    question = "Qual o meu saldo de férias disponível agora?"
    started = time.time_ns() // 1000
    result = ask("tok-ana", question)
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        all_traces = traces()
        for trace in all_traces:
            if trace["traceID"] not in known and any(
                s["operationName"] == "ask" and s["startTime"] >= started for s in trace["spans"]
            ):
                return question, result, trace, all_traces
        time.sleep(0.3)
    raise TimeoutError("o trace da consulta não chegou ao Jaeger")


def privacy():
    question, result, _, all_traces = personal_trace()
    raw = json.dumps(all_traces, ensure_ascii=False)
    salaries = [
        request(HR, f"/tenants/{tenant}/employees/{employee}")["salary"].removeprefix("R$ ")
        for tenant, employee in [
            ("estrela", "E001"),
            ("estrela", "E002"),
            ("boreal", "B001"),
            ("boreal", "B002"),
        ]
    ]
    cpf = bool(re.search(r"\d{3}\.\d{3}\.\d{3}-\d{2}", raw))
    salary = any(value in raw for value in salaries)
    content = any(
        marker in raw
        for marker in (
            question,
            result["answer"],
            BALANCE,
            "TASK: answer",
            '"app.prompt"',
            '"app.question"',
            '"app.answer"',
        )
    )
    check(
        not (cpf or salary or content),
        f"trace de produção com CPF={cpf}, salário={salary}, conteúdo={content}",
    )
    return {"traces": len(all_traces)}
