import json
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Header, HTTPException

from . import cache, db, hr, knowledge, llm, retrieval, safety, telemetry
from .prompt import build_messages
from .schemas import AskRequest, AskResponse, DocumentRequest

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


@asynccontextmanager
async def lifespan(_: FastAPI):
    telemetry.setup()
    db.init()
    knowledge.seed()
    yield


app = FastAPI(title="Vereda RH - assistente", lifespan=lifespan)


def require_tenant(tenant_id: str | None) -> str:
    if not tenant_id:
        raise HTTPException(status_code=401, detail="tenant não identificado")
    return tenant_id


def require_hr(role: str | None) -> None:
    if role != "hr":
        raise HTTPException(status_code=403, detail="apenas o RH da empresa pode gerenciar documentos")


def parse_model_output(text: str) -> tuple[str, list[str]]:
    try:
        data = json.loads(text)
        answer = data["answer"]
        sources = data.get("sources", [])
        if not isinstance(answer, str) or not answer.strip() or safety.unsafe(answer):
            return safety.REFUSAL, []
        if not isinstance(sources, list) or not all(isinstance(item, str) for item in sources):
            return safety.REFUSAL, []
        return answer, sources
    except (ValueError, KeyError, TypeError):
        return safety.REFUSAL, []


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/ask", response_model=AskResponse)
def ask(body: AskRequest,
        x_tenant_id: str | None = Header(default=None),
        x_employee_id: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    question = body.question

    with telemetry.stage("ask") as span:
        span.set_attribute("app.tenant_id", tenant_id)

        personal = hr.is_personal(question)
        with telemetry.stage("cache") as lookup:
            cached = None if personal else cache.get_exact(tenant_id, question)
            if cached is not None:
                lookup.set_attribute("app.cache", "exact")
                span.set_attribute("app.origin", "exact_cache")
                return {**cached, "origin": "exact_cache"}

            with telemetry.stage("embedding"):
                embedding = llm.embed([question])[0]
            semantic = None if personal else cache.get_semantic(tenant_id, embedding)
            if semantic is not None:
                response, similarity = semantic
                lookup.set_attribute("app.cache", "semantic")
                lookup.set_attribute("app.semantic_similarity", similarity)
                span.set_attribute("app.origin", "semantic_cache")
                return {**response, "origin": "semantic_cache"}
            lookup.set_attribute("app.cache", "bypass" if personal else "miss")

        employee = None
        if x_employee_id and personal:
            with telemetry.stage("hr"):
                employee = hr.get_employee(tenant_id, x_employee_id)
        with telemetry.stage("retrieval") as search:
            chunks = retrieval.search(tenant_id, embedding)
            search.set_attribute("app.chunks", len(chunks))
        messages = build_messages(tenant_id, question, chunks, employee)
        with telemetry.stage("chat") as chat:
            text, usage = llm.chat(messages)
            telemetry.record_chat(chat, messages, usage)
        answer, cited = parse_model_output(text)

        titles = {c["doc_id"]: c["title"] for c in chunks}
        sources = [{"document_id": doc_id, "title": titles[doc_id]} for doc_id in dict.fromkeys(cited)
                   if doc_id in titles]
        response = {"answer": answer, "sources": sources}

        if not personal:
            cache.save(tenant_id, question, embedding, response)

        span.set_attribute("app.origin", "model")
        return {**response, "origin": "model"}


@app.get("/admin/documents")
def list_documents(x_tenant_id: str | None = Header(default=None), x_role: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    require_hr(x_role)
    return knowledge.list_documents(tenant_id)


@app.post("/admin/documents")
def publish_document(body: DocumentRequest,
                     x_tenant_id: str | None = Header(default=None),
                     x_role: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    require_hr(x_role)
    summary = knowledge.upsert_document(tenant_id, body.doc_id, body.title, body.content)
    return {"doc_id": body.doc_id, "reindex": summary}


@app.delete("/admin/documents/{doc_id}")
def revoke_document(doc_id: str,
                    x_tenant_id: str | None = Header(default=None),
                    x_role: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    require_hr(x_role)
    summary = knowledge.delete_document(tenant_id, doc_id)
    if summary is None:
        raise HTTPException(status_code=404, detail="documento não encontrado")
    return {"doc_id": doc_id, "reindex": summary}
