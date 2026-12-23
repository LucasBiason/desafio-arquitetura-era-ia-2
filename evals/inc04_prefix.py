"""Verifica o custo do prefixo pela borda e pelo histórico real do provider."""

import json
import os
import subprocess
import sys
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from .cases import Failure, check, ids
from .clients import EDGE, PROVIDER, ROOT, ask, calls, request

QUESTIONS = (
    ("Qual a operadora do plano de saúde?", "vida plena", ["plano-saude"]),
    (
        "As férias coletivas são descontadas do saldo?",
        "descontados do saldo",
        ["ferias"],
    ),
)
MODEL = "gpt-fake-large"
MIN_CACHED_TOKENS = 1024


def costs(entry):
    # Tarifas do gpt-fake-large, no contrato e na implementação do provider-fake.
    input_tokens = entry["input_tokens"]
    cached_tokens = entry["cached_tokens"]
    output_tokens = entry["output_tokens"]
    check(
        all(
            type(value) is int and value >= 0
            for value in (input_tokens, cached_tokens, output_tokens)
        )
        and input_tokens >= cached_tokens,
        "contagem inválida de tokens no provider",
    )
    input_price = Decimal("2.50")
    cached_price = Decimal("0.25")
    output_price = Decimal("10.00")
    scale = Decimal(1_000_000)
    uncached = (input_tokens * input_price + output_tokens * output_price) / scale
    calculated = uncached - cached_tokens * (input_price - cached_price) / scale
    actual = Decimal(str(entry["cost_usd"]))
    check(
        calculated == actual, "custo registrado diverge das tarifas e tokens observados"
    )
    return {
        "cost_usd": format(actual, ".8f"),
        "equivalent_uncached_usd": format(uncached, ".8f"),
        "saving_usd": format(uncached - actual, ".8f"),
    }


def evaluate(report):
    request(EDGE, "/health")
    print("POST provider /admin/reset")
    request(PROVIDER, "/admin/reset", "POST")
    previous = calls()
    check(previous == [], "o histórico do provider precisa estar vazio")

    for index, (question, required, expected_sources) in enumerate(QUESTIONS, 1):
        print(f"POST /ask [daniela] {question}")
        result = ask("tok-daniela", question)
        report["queries"].append({"question": question, **result})
        print(json.dumps(result, ensure_ascii=False))
        current = calls()
        print("GET provider /admin/calls?last=100")
        check(
            result["origin"] == "model"
            and required in result["answer"].casefold()
            and ids(result) == expected_sources,
            "consulta deve chegar ao modelo e responder a política e a fonte esperadas",
        )
        new = current[:2]
        check(
            current[2:] == previous
            and [entry["task"] for entry in new] == ["answer", "embed"]
            and all(entry["status"] == 200 for entry in new),
            "cada consulta deve acrescentar exatamente um embedding e um chat bem-sucedidos",
        )
        answer = new[0]
        check(answer["model"] == MODEL, "modelo de chat diferente do provider previsto")
        check(
            answer["input_tokens"] >= MIN_CACHED_TOKENS,
            "prefixo não alcança o limite de cache",
        )
        observed = {
            key: answer[key]
            for key in (
                "id",
                "ts",
                "model",
                "status",
                "input_tokens",
                "cached_tokens",
                "output_tokens",
                "duration_ms",
            )
        }
        observed.update(costs(answer))
        report["answers"].append(observed)
        print(
            f"Chat {index}: entrada={observed['input_tokens']} cache={observed['cached_tokens']} "
            f"saída={observed['output_tokens']} tokens"
        )
        print(
            f"  Custo medido US$ {observed['cost_usd']} | "
            f"mesma chamada sem cache US$ {observed['equivalent_uncached_usd']} | "
            f"economia US$ {observed['saving_usd']}"
        )
        previous = current

    first, second = report["answers"]
    check(first["cached_tokens"] == 0, "primeira chamada deve começar com prefixo frio")
    check(
        second["cached_tokens"] >= MIN_CACHED_TOKENS,
        "segunda chamada deve reaproveitar 1.024 tokens ou mais",
    )
    check(
        Decimal(second["saving_usd"]) > 0,
        "segunda chamada não apresenta a economia esperada",
    )


def main():
    now = datetime.now(UTC)
    report = {"started_at": now.isoformat(), "queries": [], "answers": []}
    try:
        report["revision"] = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip()
        evaluate(report)
    except Failure as exc:
        report.update(status="FAIL", reason=str(exc))
        code = 1
    except (
        OSError,
        RuntimeError,
        ValueError,
        KeyError,
        TypeError,
        InvalidOperation,
        subprocess.SubprocessError,
    ) as exc:
        report.update(status="ERROR", reason=type(exc).__name__)
        code = 2
    else:
        report["status"] = "PASS"
        code = 0

    report["exit_code"] = code
    state = Path(os.getenv("XDG_STATE_HOME") or Path.home() / ".local/state")
    path = state / "vereda-rh" / f"inc04-prefix-{now:%Y%m%dT%H%M%S.%fZ}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    print(
        report["status"], report.get("reason", "prefixo e redução de custo confirmados")
    )
    print("Relatório:", path)
    return code


if __name__ == "__main__":
    sys.exit(main())
