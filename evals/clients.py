"""Apenas a borda recebe perguntas e alterações de documentos."""

import json
import os
from contextlib import contextmanager
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
EDGE = os.getenv("EDGE_URL", "http://127.0.0.1:8000")
PROVIDER = os.getenv("PROVIDER_URL", "http://127.0.0.1:8090")
HR = os.getenv("HR_URL", "http://127.0.0.1:8091")
JAEGER = os.getenv("JAEGER_URL", "http://127.0.0.1:16686")


def request(base, path, method="GET", *, token=None, body=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    payload = json.dumps(body).encode() if body is not None else None
    req = Request(base + path, data=payload, method=method, headers=headers)
    with urlopen(req, timeout=30) as response:
        if response.status != 200:
            raise RuntimeError(f"{method} {path} respondeu {response.status}")
        return json.load(response)


def ask(token, question):
    result = request(EDGE, "/ask", "POST", token=token, body={"question": question})
    if result["origin"] not in ("model", "exact_cache", "semantic_cache"):
        raise ValueError("origem inválida")
    if not isinstance(result["answer"], str) or not result["answer"].strip():
        raise ValueError("resposta inválida")
    if not isinstance(result["sources"], list) or not all(
        isinstance(s["document_id"], str) and isinstance(s["title"], str) for s in result["sources"]
    ):
        raise ValueError("fontes inválidas")
    return result


def calls():
    return request(PROVIDER, "/admin/calls?last=100")


def publish(tenant, doc_id, title, content):
    return request(
        EDGE,
        "/admin/documents",
        "POST",
        token=f"tok-rh-{tenant}",
        body={"doc_id": doc_id, "title": title, "content": content},
    )


def delete(tenant, doc_id):
    return request(EDGE, f"/admin/documents/{doc_id}", "DELETE", token=f"tok-rh-{tenant}")


@contextmanager
def restore(tenant, doc_id):
    """O cenário parte do seed oficial. Restaura o corpo sem o front matter."""
    path = ROOT / "app" / "knowledge_base" / tenant / f"{doc_id}.md"
    header, content = path.read_text(encoding="utf-8").split("\n---\n", 1)
    title = next(
        line.removeprefix("title: ").strip() for line in header.splitlines() if line.startswith("title: ")
    )
    try:
        yield
    finally:
        publish(tenant, doc_id, title, content.strip())


@contextmanager
def temporary_document(doc_id, title, content):
    publish("boreal", doc_id, title, content)
    try:
        yield
    finally:
        delete("boreal", doc_id)
