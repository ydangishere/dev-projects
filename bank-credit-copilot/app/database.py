"""PostgreSQL + pgvector storage used by the Docker demo.

The source policy stays in reviewed Markdown. At startup it is versioned and synced into
relational tables; each clause also receives a deterministic local embedding so the demo
can exercise real pgvector search without downloading another ML model. Production should
replace :func:`deterministic_embedding` with a Vietnamese embedding service.
"""

from __future__ import annotations

import hashlib
import math
from datetime import UTC, datetime
from typing import Any

from .textutil import tokens

EMBEDDING_DIMENSIONS = 256


def deterministic_embedding(text: str, dimensions: int = EMBEDDING_DIMENSIONS) -> list[float]:
    """Return a stable, normalized hashing-vector embedding for a short text.

    Unigrams and bigrams make the simulated vector retrieval less brittle than a one-hot
    token bag while remaining deterministic, offline and fast enough for tests and demos.
    """
    words = tokens(text)
    features = [f"u:{word}" for word in words]
    features += [f"b:{left}_{right}" for left, right in zip(words, words[1:], strict=False)]
    vector = [0.0] * dimensions
    for feature in features:
        digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
        bucket = int.from_bytes(digest[:4], "big") % dimensions
        sign = 1.0 if digest[4] & 1 else -1.0
        vector[bucket] += sign
    length = math.sqrt(sum(value * value for value in vector))
    return [value / length for value in vector] if length else vector


class PostgresStore:
    """Small synchronous repository for policy clauses, vectors and audit events."""

    def __init__(self, url: str):
        self.url = url
        self._init_schema()

    @staticmethod
    def _modules():
        try:
            import psycopg
            from pgvector import Vector
            from pgvector.psycopg import register_vector
            from psycopg.types.json import Jsonb
        except ImportError as exc:  # pragma: no cover - only possible in a partial install
            raise RuntimeError("PostgreSQL support requires psycopg and pgvector") from exc
        return psycopg, Vector, register_vector, Jsonb

    def _connect(self):
        psycopg, _, register_vector, _ = self._modules()
        connection = psycopg.connect(self.url, connect_timeout=5)
        register_vector(connection)
        return connection

    def _init_schema(self) -> None:
        psycopg, _, register_vector, _ = self._modules()
        with psycopg.connect(self.url, connect_timeout=5, autocommit=True) as connection:
            connection.execute("CREATE EXTENSION IF NOT EXISTS vector")
            register_vector(connection)
            connection.execute("""
                CREATE TABLE IF NOT EXISTS policy_versions (
                    version TEXT PRIMARY KEY,
                    source_sha256 TEXT NOT NULL,
                    clause_count INTEGER NOT NULL,
                    loaded_at TIMESTAMPTZ NOT NULL DEFAULT now()
                )
            """)
            connection.execute(f"""
                CREATE TABLE IF NOT EXISTS policy_clauses (
                    version TEXT NOT NULL REFERENCES policy_versions(version) ON DELETE CASCADE,
                    clause_id TEXT NOT NULL,
                    article TEXT NOT NULL,
                    text TEXT NOT NULL,
                    embedding vector({EMBEDDING_DIMENSIONS}) NOT NULL,
                    PRIMARY KEY (version, clause_id)
                )
            """)
            connection.execute("""
                CREATE INDEX IF NOT EXISTS policy_clauses_embedding_hnsw
                ON policy_clauses USING hnsw (embedding vector_cosine_ops)
            """)
            connection.execute("""
                CREATE TABLE IF NOT EXISTS audit_events (
                    audit_id TEXT PRIMARY KEY,
                    created_at TIMESTAMPTZ NOT NULL,
                    event_type TEXT NOT NULL,
                    payload JSONB NOT NULL
                )
            """)
            connection.execute("""
                CREATE INDEX IF NOT EXISTS audit_events_created_at
                ON audit_events (created_at DESC)
            """)

    def sync_policy(self, version: str, source_sha256: str, clauses: list[dict[str, str]]) -> None:
        """Atomically replace one policy version and its vector rows."""
        _, Vector, _, _ = self._modules()
        rows = [
            (version, clause["clause_id"], clause["article"], clause["text"],
             Vector(deterministic_embedding(f"{clause['article']} {clause['text']}")))
            for clause in clauses
        ]
        with self._connect() as connection:
            connection.execute("""
                INSERT INTO policy_versions (version, source_sha256, clause_count, loaded_at)
                VALUES (%s, %s, %s, now())
                ON CONFLICT (version) DO UPDATE SET
                    source_sha256 = EXCLUDED.source_sha256,
                    clause_count = EXCLUDED.clause_count,
                    loaded_at = EXCLUDED.loaded_at
            """, (version, source_sha256, len(rows)))
            connection.execute("DELETE FROM policy_clauses WHERE version = %s", (version,))
            with connection.cursor() as cursor:
                cursor.executemany("""
                    INSERT INTO policy_clauses (version, clause_id, article, text, embedding)
                    VALUES (%s, %s, %s, %s, %s)
                """, rows)

    def search_policy(self, version: str, query: str, k: int) -> list[dict[str, Any]]:
        """Return nearest policy clauses using pgvector cosine distance."""
        _, Vector, _, _ = self._modules()
        vector = Vector(deterministic_embedding(query))
        with self._connect() as connection:
            rows = connection.execute("""
                SELECT clause_id, article, text, 1 - (embedding <=> %s) AS score
                FROM policy_clauses
                WHERE version = %s
                ORDER BY embedding <=> %s
                LIMIT %s
            """, (vector, version, vector, k)).fetchall()
        return [
            {"clause_id": row[0], "article": row[1], "text": row[2], "score": round(float(row[3]), 3)}
            for row in rows
        ]

    def insert_audit(self, record: dict[str, Any]) -> None:
        _, _, _, Jsonb = self._modules()
        payload = {key: value for key, value in record.items() if key not in {"audit_id", "at", "event"}}
        created_at = datetime.fromisoformat(record["at"])
        with self._connect() as connection:
            connection.execute("""
                INSERT INTO audit_events (audit_id, created_at, event_type, payload)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (audit_id) DO NOTHING
            """, (record["audit_id"], created_at, record["event"], Jsonb(payload)))

    def tail_audit(self, limit: int) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute("""
                SELECT audit_id, created_at, event_type, payload
                FROM audit_events
                ORDER BY created_at DESC
                LIMIT %s
            """, (limit,)).fetchall()
        result = []
        for audit_id, created_at, event_type, payload in rows:
            at = created_at.astimezone(UTC).isoformat(timespec="seconds")
            result.append({"audit_id": audit_id, "at": at, "event": event_type, **payload})
        return result

    def status(self) -> dict[str, Any]:
        with self._connect() as connection:
            policy_versions = connection.execute("SELECT count(*) FROM policy_versions").fetchone()[0]
            policy_clauses = connection.execute("SELECT count(*) FROM policy_clauses").fetchone()[0]
            audit_events = connection.execute("SELECT count(*) FROM audit_events").fetchone()[0]
        return {
            "connected": True,
            "engine": "postgresql+pgvector",
            "embedding": f"deterministic-hash-{EMBEDDING_DIMENSIONS}",
            "policy_versions": policy_versions,
            "policy_clauses": policy_clauses,
            "audit_events": audit_events,
        }
