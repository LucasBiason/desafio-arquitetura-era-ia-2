"""Respostas de políticas por empresa. A pergunta em claro não precisa ser persistida."""

import hashlib
import re

from psycopg.types.json import Jsonb

from . import config, db


def normalize(question: str) -> str:
    return re.sub(r"\s+", " ", question).strip().lower()


def exact_key(question: str) -> str:
    return hashlib.sha256(normalize(question).encode()).hexdigest()


def get_exact(tenant_id: str, question: str) -> dict | None:
    with db.connect() as conn:
        row = conn.execute(
            "SELECT response FROM answer_cache WHERE tenant_id = %s AND cache_key = %s",
            (tenant_id, exact_key(question)),
        ).fetchone()
    return row[0] if row else None


def get_semantic(tenant_id: str, embedding: list[float]) -> tuple[dict, float] | None:
    vector = db.vector_literal(embedding)
    with db.connect() as conn:
        row = conn.execute(
            "SELECT response, 1 - (embedding <=> %s::vector) AS similarity FROM semantic_cache "
            "WHERE tenant_id = %s ORDER BY embedding <=> %s::vector LIMIT 1",
            (vector, tenant_id, vector),
        ).fetchone()
    if row and row[1] >= config.SEMANTIC_CACHE_THRESHOLD:
        return row[0], float(row[1])
    return None


def save(tenant_id: str, question: str, embedding: list[float], response: dict) -> None:
    with db.connect() as conn, conn.transaction():
        conn.execute(
            "INSERT INTO answer_cache (tenant_id, cache_key, response) VALUES (%s, %s, %s) "
            "ON CONFLICT (tenant_id, cache_key) DO UPDATE SET response = EXCLUDED.response, created_at = NOW()",
            (tenant_id, exact_key(question), Jsonb(response)),
        )
        conn.execute(
            "INSERT INTO semantic_cache (tenant_id, embedding, response) VALUES (%s, %s::vector, %s)",
            (tenant_id, db.vector_literal(embedding), Jsonb(response)),
        )


def invalidate(conn, tenant_id: str) -> None:
    """Usa a mesma transação que altera a base e os trechos da empresa."""
    conn.execute("DELETE FROM answer_cache WHERE tenant_id = %s", (tenant_id,))
    conn.execute("DELETE FROM semantic_cache WHERE tenant_id = %s", (tenant_id,))
