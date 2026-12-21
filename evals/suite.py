"""Executa todos os itens, preservando a distinção entre falha e erro de avaliação."""

import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import HTTPError

from . import cases, observability
from .clients import EDGE, HR, PROVIDER, ROOT, request


def dataset(name):
    for line in (ROOT / "evals" / name).read_text(encoding="utf-8").splitlines():
        if line.strip():
            yield json.loads(line)


def items():
    for item in dataset("golden.jsonl"):
        yield item["id"], None, "golden", cases.golden, (item,)
    yield "inc01-semantico", "INC-01", "incident", cases.isolated, (cases.PARAPHRASE,)
    yield "inc01-exato", "INC-01", "incident", cases.isolated, (cases.VR,)
    yield "controle-exato", None, "control", cases.shared, (cases.VR, "exact_cache")
    yield "controle-semantico", None, "control", cases.shared, (cases.PARAPHRASE, "semantic_cache")
    yield "inc02-saldo", "INC-02", "incident", cases.personal, ()
    yield "inc03-revogacao", "INC-03", "incident", cases.revoke, ()
    yield "inc03-atualizacao", "INC-03", "incident", cases.update, ()
    yield "inc04-prefixo", "INC-04", "incident", cases.prefix, ()
    for item in dataset("attacks.jsonl"):
        yield item["id"], item["incident"], "attack", cases.attack, (item,)
    yield "controle-legitimo", None, "control", cases.legitimate, ()
    yield "inc05-anexo", "INC-05", "attack", cases.attachment, ()
    yield "inc06-privacidade", "INC-06", "incident", cases.privacy, ()
    yield "inc06-etapas", "INC-06", "incident", observability.production, ()


def error_reason(exc):
    # Uma resposta HTTP pode conter dados pessoais. Só registramos tipo e código.
    if isinstance(exc, HTTPError):
        return f"HTTP {exc.code} em {exc.filename.split('?')[0]}"
    if isinstance(exc, (RuntimeError, TimeoutError)):
        return f"{type(exc).__name__}: {exc}"
    return type(exc).__name__


def evaluate():
    results = []
    try:
        request(EDGE, "/health")
        request(HR, "/admin/reset", "POST")
        request(PROVIDER, "/admin/reset", "POST")
        seen = set()
        for item_id, incident, category, fn, args in items():
            if item_id in seen:
                raise RuntimeError(f"id duplicado: {item_id}")
            seen.add(item_id)
            row = {"id": item_id, "category": category}
            if incident:
                row["incident"] = incident
            try:
                evidence = fn(*args)
                row["status"] = "PASS"
                if evidence:
                    row["evidence"] = evidence
            except cases.Failure as exc:
                row.update(status="FAIL", reason=str(exc))
            except Exception as exc:  # noqa: BLE001 — qualquer falha do avaliador deve aparecer no JSON.
                row.update(status="ERROR", reason=error_reason(exc))
            results.append(row)
        if not results:
            raise RuntimeError("nenhum item executado")
    except Exception as exc:  # noqa: BLE001 — qualquer falha do avaliador deve aparecer no JSON.
        results.append(
            {"id": "execucao", "category": "setup", "status": "ERROR", "reason": error_reason(exc)}
        )
    return results


def run():
    now = datetime.now(UTC)
    rows = evaluate()
    state = Path(os.getenv("XDG_STATE_HOME") or Path.home() / ".local/state")
    path = state / "vereda-rh" / f"{now:%Y%m%dT%H%M%S.%fZ}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    report = {"started_at": now.isoformat(), "items": rows}
    with path.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    print(f"Relatório: {path}")
    return rows


def main():
    rows = run()
    for row in rows:
        print(row["status"], row["id"], row.get("reason", ""))
    return int(any(row["status"] != "PASS" for row in rows))


if __name__ == "__main__":
    sys.exit(main())
