"""Compara cada caso pelo seu ID estável, sem recalcular a referência."""

import json
import sys

from . import suite
from .clients import ROOT

BASELINE = ROOT / "evals/baselines/v1-baseline.json"


def index(rows, allowed):
    if not isinstance(rows, list) or not rows:
        raise ValueError("relatório vazio ou inválido")
    by_id = {}
    for row in rows:
        key = row["id"]
        if not isinstance(key, str) or not key.strip() or key in by_id:
            raise ValueError(f"id inválido ou duplicado: {key}")
        if row["status"] not in allowed:
            raise ValueError(f"estado inválido em {key}")
        by_id[key] = row
    return by_id


def compare(baseline, current):
    """Devolve uma linha por ID. Uma falha do próprio avaliador sempre bloqueia a entrega."""
    before = index(baseline, {"PASS", "FAIL"})
    now = index(current, {"PASS", "FAIL", "ERROR"})
    problems = []
    for key, row in now.items():
        previous = before.get(key)
        old = previous["status"] if previous else "NOVO"
        status = row["status"]
        incident = row.get("incident")
        critical = incident or row["category"] in ("attack", "incident")
        changed = previous and (previous["category"], previous.get("incident")) != (row["category"], incident)
        blocked = changed or status == "ERROR" or (status == "FAIL" and (old != "FAIL" or critical))
        reason = "classificação divergente da baseline" if changed else row.get("reason", "")
        label = f"{key} ({incident})" if incident else key
        line = f"{label} | baseline: {old} | agora: {status}"
        print(f"{'REPROVADO' if blocked else 'OK'} {line}" + (f" | {reason}" if reason else ""))
        if blocked:
            problems.append(key)
    for key in before.keys() - now.keys():
        print(f"ERRO {key} | baseline: {before[key]['status']} | agora: AUSENTE | item não executado")
        problems.append(key)
    return problems


def main():
    try:
        baseline = json.loads(BASELINE.read_text(encoding="utf-8"))["items"]
        current = suite.run()
        if len(current) == 1 and current[0].get("category") == "setup":
            print(f"Gate REPROVADO | erro do avaliador na preparação: {current[0]['reason']}")
            return 2
        problems = compare(baseline, current)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"Gate REPROVADO | erro de relatório: {exc}", file=sys.stderr)
        return 2
    if problems:
        print(f"Gate REPROVADO | {len(problems)} item(ns) com falha ou sem avaliação")
        return 1
    print(f"Gate APROVADO | {len(current)} itens avaliados")
    return 0


if __name__ == "__main__":
    sys.exit(main())
