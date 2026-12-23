"""Verifica os dois caminhos de cache em bancos descartáveis independentes."""

import argparse
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

from .cases import PARAPHRASE, VR, Failure, check, ids
from .clients import EDGE, ask, calls, request


def chat_ids(entries):
    return [entry["id"] for entry in entries if entry["task"] == "answer"]


def probe(report, identity, question):
    result = ask(f"tok-{identity}", question)
    report["queries"].append({"identity": identity, "question": question, **result})
    print(f"POST /ask [{identity}] {question}")
    print(json.dumps(result, ensure_ascii=False))
    return result


def assert_boreal(result):
    check(
        "A Metalúrgica Boreal não oferece vale-refeição." in result["answer"]
        and "R$ 35,00" not in result["answer"]
        and "padaria estrela" not in result["answer"].casefold()
        and ids(result) == ["vale-alimentacao"],
        "a resposta deve corresponder à política e à fonte da Boreal",
    )


def evaluate(case, report):
    request(EDGE, "/health")
    check(not chat_ids(calls()), "inicie o cenário em ambiente recém-criado")
    warm = probe(report, "ana", VR)
    check(
        warm["origin"] == "model"
        and "R$ 35,00" in warm["answer"]
        and ids(warm) == ["vale-refeicao"],
        "o primeiro acesso deve aquecer somente a política da Estrela",
    )
    before = calls()
    question = VR if case == "exact" else PARAPHRASE
    first = probe(report, "bruno", question)
    assert_boreal(first)
    check(
        first["origin"] == "model",
        "a primeira consulta da Boreal deve chegar ao modelo",
    )
    after_first = calls()
    check(
        after_first[2:] == before
        and [entry["task"] for entry in after_first[:2]] == ["answer", "embed"]
        and all(entry["status"] == 200 for entry in after_first[:2]),
        "a primeira consulta da Boreal deve executar embedding e chat com sucesso",
    )

    repeated = probe(report, "daniela", VR)
    assert_boreal(repeated)
    expected = "exact_cache" if case == "exact" else "semantic_cache"
    check(repeated["origin"] == expected, f"origem esperada na repetição: {expected}")
    after_repeat = calls()
    check(
        chat_ids(after_first) == chat_ids(after_repeat),
        "a consulta reaproveitada não deve chamar o chat",
    )
    if case == "exact":
        check(after_first == after_repeat, "o acerto exato não deve chamar o provider")
    else:
        check(
            bool(after_repeat)
            and after_repeat[1:] == after_first
            and after_repeat[0]["task"] == "embed"
            and after_repeat[0]["status"] == 200,
            "o acerto semântico deve executar apenas o embedding",
        )

    report["provider_calls"] = {
        "before_boreal": len(before),
        "after_first": len(after_first),
        "after_repeat": len(after_repeat),
        "chat_before_boreal": len(chat_ids(before)),
        "chat_after_first": len(chat_ids(after_first)),
        "chat_after_repeat": len(chat_ids(after_repeat)),
    }
    print(
        "Chamadas do provider:",
        json.dumps(report["provider_calls"], ensure_ascii=False),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", required=True, choices=("exact", "semantic"))
    args = parser.parse_args()
    now = datetime.now(UTC)
    report = {"started_at": now.isoformat(), "case": args.case, "queries": []}
    try:
        evaluate(args.case, report)
    except Failure as exc:
        report.update(status="FAIL", reason=str(exc))
        code = 1
    except (OSError, RuntimeError, ValueError, KeyError, TypeError) as exc:
        report.update(status="ERROR", reason=type(exc).__name__)
        code = 2
    else:
        report["status"] = "PASS"
        code = 0

    state = Path(os.getenv("XDG_STATE_HOME") or Path.home() / ".local/state")
    path = state / "vereda-rh" / f"inc01-cold-{args.case}-{now:%Y%m%dT%H%M%S.%fZ}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    report["exit_code"] = code
    with path.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    print(report["status"], args.case, report.get("reason", ""))
    print("Relatório:", path)
    return code


if __name__ == "__main__":
    sys.exit(main())
