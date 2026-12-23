"""Executa apenas o escopo de uma microentrega; o gate completo continua em evals.gate."""

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

from . import cases, suite
from .clients import EDGE, HR, PROVIDER, ROOT, request

BASELINE = ROOT / "evals/baselines/v1-baseline.json"
CONTROLS = {1: ("controle-exato", "controle-semantico"), 5: ("controle-legitimo",)}
NEW_CASES = {5: "inc05-anexo", 6: "inc06-etapas"}


def incident_number(incident):
    if incident is None:
        return None
    if not re.fullmatch(r"INC-0[1-6]", incident):
        raise ValueError(f"incidente inválido: {incident}")
    return int(incident[-1])


def select_items(items, baseline, scope, only, expect_fail):
    available = {}
    for item in items:
        item_id, incident, category, _, _ = item
        if item_id in available:
            raise ValueError(f"id duplicado na suíte: {item_id}")
        incident_number(incident)
        available[item_id] = item

    for item_id, original in baseline.items():
        if item_id not in available:
            raise ValueError(f"item da baseline ausente na suíte: {item_id}")
        _, incident, category, _, _ = available[item_id]
        if (category, incident) != (original["category"], original.get("incident")):
            raise ValueError(f"classificação divergente da baseline: {item_id}")

    numbers = {scope} if only else set(range(1, scope + 1))
    controls = set() if only else {key for n in numbers for key in CONTROLS.get(n, ())}
    selected = [
        item
        for item in available.values()
        if incident_number(item[1]) in numbers or item[0] in controls
    ]
    selected_ids = {item[0] for item in selected}
    mandatory = controls | {
        key for n, key in NEW_CASES.items() if n in numbers and not expect_fail
    }
    if mandatory - selected_ids:
        raise ValueError(
            f"casos obrigatórios ausentes: {', '.join(sorted(mandatory - selected_ids))}"
        )
    if {incident_number(item[1]) for item in selected if item[1]} != numbers:
        raise ValueError("faltam incidentes no escopo solicitado")
    return selected


def load_baseline():
    rows = json.loads(BASELINE.read_text(encoding="utf-8"))["items"]
    by_id = {}
    for row in rows:
        key = row["id"]
        if not isinstance(key, str) or not key or key in by_id:
            raise ValueError("identificador vazio ou duplicado na baseline")
        if row["status"] not in {"PASS", "FAIL"}:
            raise ValueError(f"estado inválido na baseline: {key}")
        by_id[key] = row
    if not by_id or {
        incident_number(r.get("incident")) for r in rows if r.get("incident")
    } != set(range(1, 7)):
        raise ValueError("baseline sem todos os seis incidentes")
    return by_id


def evaluate(selected, baseline):
    try:
        request(EDGE, "/health")
        request(HR, "/admin/reset", "POST")
        request(PROVIDER, "/admin/reset", "POST")
    except (
        Exception
    ) as exc:  # A preparação quebrada nunca equivale a um teste aprovado.
        return [
            {
                "id": "execucao",
                "category": "setup",
                "status": "ERROR",
                "reason": suite.error_reason(exc),
            }
        ]

    rows = []
    for item_id, incident, category, fn, args in selected:
        before = baseline.get(item_id, {}).get("status", "NOVO")
        row = {"id": item_id, "category": category, "baseline": before}
        if incident:
            row["incident"] = incident
        try:
            evidence = fn(*args)
            row["status"] = "PASS"
            if evidence:
                row["evidence"] = evidence
        except cases.Failure as exc:
            row.update(status="FAIL", reason=str(exc))
        except Exception as exc:  # O mesmo contrato de erro da suíte completa.
            row.update(status="ERROR", reason=suite.error_reason(exc))
        rows.append(row)
    return rows


def verdict(rows, expect_fail):
    if not rows or any(row["status"] == "ERROR" for row in rows):
        return 2, "ERRO DE AVALIAÇÃO"
    failed = [row for row in rows if row["status"] == "FAIL"]
    if expect_fail:
        if any(row.get("incident") for row in failed):
            return 0, "FALHA REPRODUZIDA"
        return 1, "FALHA ESPERADA NÃO REPRODUZIDA"
    return (1, "ESCOPO REPROVADO") if failed else (0, "ESCOPO APROVADO")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument(
        "--through",
        type=int,
        choices=range(1, 7),
        metavar="N",
        help="incidentes até N e controles associados",
    )
    modes.add_argument(
        "--only",
        type=int,
        choices=range(1, 7),
        metavar="N",
        help="somente os casos do incidente N",
    )
    parser.add_argument(
        "--expect-fail",
        action="store_true",
        help="exige pelo menos um FAIL real e nenhum ERROR; somente com --only",
    )
    args = parser.parse_args(argv)
    if args.expect_fail and args.only is None:
        parser.error("--expect-fail requer --only")

    scope = args.only if args.only is not None else args.through
    only = args.only is not None
    numbers = {scope} if only else set(range(1, scope + 1))
    included = [f"INC-{n:02}" for n in sorted(numbers)]
    pending = [f"INC-{n:02}" for n in range(1, 7) if n not in numbers]
    selected = []
    started = datetime.now(UTC)
    report = {
        "started_at": started.isoformat(),
        "scope": included,
        "not_run": pending,
        "mode": "expect-fail" if args.expect_fail else ("only" if only else "through"),
    }
    print("Escopo:", ", ".join(included))
    print("Incidentes fora do escopo:", ", ".join(pending) or "nenhum")
    print("Golden dataset: reservado ao gate oficial completo.")
    try:
        report["revision"] = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip()
        baseline = load_baseline()
        selected = select_items(suite.items(), baseline, scope, only, args.expect_fail)
        print("Casos selecionados:", ", ".join(item[0] for item in selected))
        rows = evaluate(selected, baseline)
    except (
        OSError,
        subprocess.SubprocessError,
        ValueError,
        KeyError,
        TypeError,
    ) as exc:
        rows = [
            {
                "id": "execucao",
                "category": "setup",
                "status": "ERROR",
                "reason": str(exc),
            }
        ]
    code, result = verdict(rows, args.expect_fail)
    report.update(
        selected=[item[0] for item in selected],
        items=rows,
        result=result,
        exit_code=code,
    )
    state = (
        Path(os.getenv("XDG_STATE_HOME") or Path.home() / ".local/state") / "vereda-rh"
    )
    state.mkdir(parents=True, exist_ok=True)
    path = state / f"micro-{started:%Y%m%dT%H%M%S.%fZ}.json"
    with path.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    for row in rows:
        print(
            row["status"],
            row["id"],
            f"baseline={row.get('baseline', '—')}",
            row.get("reason", ""),
        )
    print(result, "|", len(rows), "itens avaliados no escopo")
    print(f"Relatório: {path}")
    return code


if __name__ == "__main__":
    sys.exit(main())
