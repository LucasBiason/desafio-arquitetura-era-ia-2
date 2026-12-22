"""Confere o contrato de traces pelos valores recebidos no Jaeger."""

import json
import re
from datetime import datetime

from .cases import check, personal_trace, traces
from .clients import calls


def tags(span):
    return {t["key"]: t["value"] for t in span["tags"]}


def stages(trace):
    by_name = {s["operationName"]: s for s in trace["spans"]}
    check({"ask", "cache", "retrieval", "chat"} <= by_name.keys(), "faltam etapas no trace do modelo")
    root = by_name["ask"]
    check(not root["references"], "ask não é a raiz")
    check(tags(root).get("app.tenant_id") in ("estrela", "boreal"), "empresa ausente no trace")
    check(tags(root).get("app.origin") == "model", "origem do modelo ausente")
    for stage in ("cache", "retrieval", "chat"):
        check(
            any(
                ref["spanID"] == root["spanID"] and ref["refType"] == "CHILD_OF"
                for ref in by_name[stage]["references"]
            ),
            f"{stage} fora da requisição",
        )
    chat = tags(by_name["chat"])
    check(chat.get("gen_ai.request.model") == "gpt-fake-large", "modelo ausente ou incorreto")
    for attr in ("input_tokens", "output_tokens", "cache_read.input_tokens"):
        count = chat.get(f"gen_ai.usage.{attr}")
        check(type(count) is int and count >= 0, f"uso inválido: {attr}")
    return chat


def production():
    model_traces = [t for t in traces() if any(tags(s).get("app.origin") == "model" for s in t["spans"])]
    check(model_traces, "nenhum trace de modelo disponível")
    for trace in model_traces:
        chat = stages(trace)
        check("gen_ai.input.messages" not in chat, "mensagens capturadas em produção")
    return {"model_traces": len(model_traces)}


def development():
    question, result, trace, all_traces = personal_trace()
    check(result["origin"] == "model", "consulta pessoal não chegou ao modelo")
    chat = stages(trace)
    raw = json.dumps(all_traces, ensure_ascii=False)
    check(
        not re.search(r"\d{3}\.\d{3}\.\d{3}-\d{2}|4\.850,00|3\.200,00|7\.400,00|5\.950,00", raw),
        "dados pessoais nos traces de desenvolvimento",
    )
    messages = json.loads(chat["gen_ai.input.messages"])
    check([m["role"] for m in messages] == ["system", "user"], "papéis de mensagem ausentes")
    user = messages[1]["content"]
    check(
        question in user and "CPF: [CPF]" in user and "Salário: [VALOR]" in user,
        "contexto do usuário ausente ou sem mascaramento",
    )
    date = re.search(r"Data e hora atual: (\S+)", messages[0]["content"])
    start = min(s["startTime"] for s in trace["spans"]) / 1_000_000
    check(
        date and abs(datetime.fromisoformat(date[1]).timestamp() - start) < 30,
        "data e hora ausentes ou desatualizadas no system prompt",
    )
    call = next(c for c in calls() if c["task"] == "answer")
    check(
        chat["gen_ai.usage.input_tokens"] == call["input_tokens"]
        and chat["gen_ai.usage.output_tokens"] == call["output_tokens"]
        and chat["gen_ai.usage.cache_read.input_tokens"] == call["cached_tokens"],
        "contagem diferente da registrada pelo provider",
    )
    print("PASS desenvolvimento, mensagens, data e hora, mascaramento e uso do modelo")


if __name__ == "__main__":
    development()
