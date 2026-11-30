from __future__ import annotations

import math
from pathlib import Path

import pytest

from app.audit import AuditLog
from app.database import EMBEDDING_DIMENSIONS, deterministic_embedding
from app.policy import PolicyIndex

ROOT = Path(__file__).resolve().parents[1]


class FakeDatabase:
    def __init__(self):
        self.clauses: list[dict] = []
        self.audit: list[dict] = []

    def sync_policy(self, version, source_sha256, clauses):
        self.version = version
        self.source_sha256 = source_sha256
        self.clauses = clauses

    def search_policy(self, version, query, k):
        clause = next(item for item in self.clauses if item["clause_id"] == "5.3")
        return [{**clause, "score": 0.91}]

    def insert_audit(self, record):
        self.audit.append(record)

    def tail_audit(self, limit):
        return list(reversed(self.audit[-limit:]))


def test_deterministic_embedding_is_stable_and_normalized():
    first = deterministic_embedding("DTI tối đa 50 phần trăm")
    second = deterministic_embedding("DTI tối đa 50 phần trăm")
    unrelated = deterministic_embedding("giá vàng và thời tiết")
    assert len(first) == EMBEDDING_DIMENSIONS and first == second
    assert math.isclose(math.sqrt(sum(value * value for value in first)), 1.0)
    assert sum(a * b for a, b in zip(first, second, strict=True)) > \
        sum(a * b for a, b in zip(first, unrelated, strict=True))


def test_policy_and_audit_can_use_database_adapter(tmp_path):
    database = FakeDatabase()
    policy = PolicyIndex(ROOT / "policies" / "consumer_loan_policy.md", database)
    assert policy.backend == "postgresql+pgvector"
    assert len(database.clauses) == len(policy.clauses)
    assert policy.search("DTI tối đa là bao nhiêu?")[0][0].clause_id == "5.3"

    audit = AuditLog(tmp_path / "fallback.jsonl", database)
    audit_id = audit.write("test_event", {"case_id": "HS-TEST"})
    assert audit.backend == "postgresql-jsonb"
    assert audit.tail(1)[0] == database.audit[0]
    assert audit.tail(1)[0]["audit_id"] == audit_id
    assert not audit.path.exists()


@pytest.mark.parametrize("operation", ["sync_policy", "search_policy"])
def test_policy_falls_back_when_database_fails(operation, monkeypatch):
    database = FakeDatabase()

    def unavailable(*args, **kwargs):
        raise ConnectionError("database unavailable")

    monkeypatch.setattr(database, operation, unavailable)
    policy = PolicyIndex(ROOT / "policies" / "consumer_loan_policy.md", database)
    assert policy.search("DTI tối đa là bao nhiêu?")[0][0].clause_id == "5.3"
    assert policy.backend == "bm25-memory"
    assert "ConnectionError" in policy.status()["error"]


def test_audit_preserves_record_locally_when_database_write_fails(tmp_path, monkeypatch):
    database = FakeDatabase()

    def unavailable(record):
        raise ConnectionError("database unavailable")

    monkeypatch.setattr(database, "insert_audit", unavailable)
    audit = AuditLog(tmp_path / "fallback.jsonl", database)
    audit_id = audit.write("test_event", {"case_id": "HS-TEST"})
    assert audit.backend == "jsonl-file"
    assert "ConnectionError" in audit.status()["error"]
    assert audit.tail(1)[0]["audit_id"] == audit_id
    assert AuditLog(audit.path).tail(1)[0]["case_id"] == "HS-TEST"
