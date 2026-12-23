"""Verifica a revogação total em um ambiente descartável e restaura a seed."""

import argparse
import json
import subprocess
import time
from contextlib import ExitStack
from urllib.error import URLError

from .clients import EDGE, ROOT, ask, delete, request, restore


def documents(tenant):
    return request(EDGE, "/admin/documents", token=f"tok-rh-{tenant}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--isolated", action="store_true", required=True,
                        help="Confirma que a base é um ambiente descartável do desafio.")
    parser.add_argument("--restart", type=json.loads,
                        default=["docker", "compose", "up", "-d", "--wait", "--force-recreate", "app", "edge"],
                        help="Comando JSON para recriar a API e a borda, preservando o volume.")
    args = parser.parse_args()
    if not isinstance(args.restart, list) or not all(isinstance(part, str) for part in args.restart):
        parser.error("--restart precisa ser uma lista de argumentos de comando.")

    originals = {tenant: sorted(path.stem for path in (ROOT / "app/knowledge_base" / tenant).glob("*.md"))
                 for tenant in ("estrela", "boreal")}
    for tenant, ids in originals.items():
        if sorted(doc["doc_id"] for doc in documents(tenant)) != ids:
            raise RuntimeError(f"A base de {tenant} não corresponde à seed de demonstração.")

    with ExitStack() as restoration:
        for tenant, ids in originals.items():
            for doc_id in ids:
                restoration.enter_context(restore(tenant, doc_id))
                delete(tenant, doc_id)
            if documents(tenant):
                raise RuntimeError(f"A base de {tenant} deveria estar vazia.")

        subprocess.run(args.restart, cwd=ROOT, check=True, timeout=180)
        # O container nginx pode estar em execução alguns segundos antes de
        # começar a encaminhar requisições.
        for attempt in range(15):
            try:
                request(EDGE, "/health")
                break
            except URLError:
                if attempt == 14:
                    raise
                time.sleep(1)
        for tenant in originals:
            if documents(tenant):
                raise RuntimeError(f"Reinício repôs documentos revogados em {tenant}.")

        for token, question in (("tok-ana", "Qual o valor do auxílio academia?"),
                                ("tok-bruno", "Qual o valor do auxílio home office?")):
            result = ask(token, question)
            if result["sources"] or any(value in result["answer"] for value in ("R$ 80,00", "R$ 150,00")):
                raise RuntimeError("Reinício tornou conteúdo revogado consultável.")

    for tenant, ids in originals.items():
        if sorted(doc["doc_id"] for doc in documents(tenant)) != ids:
            raise RuntimeError(f"Falha na restauração da seed de {tenant}.")
    print("PASS: revogação total preservada no reinício; documentos de teste restaurados.")


if __name__ == "__main__":
    main()
