from __future__ import annotations

import json
import os
import uuid
from pathlib import Path

import pytest

from app import retrieval
from app.llm import LLMConfig
from app.pipeline import CreditCopilot, Settings
from app.policy import PolicyIndex, lexical_terms

ROOT = Path(__file__).resolve().parents[1]
POLICY = ROOT / "policies/consumer_loan_policy.md"


def test_bm25_regressions_include_minimum_income_and_off_topic_card(tmp_path):
    copilot = CreditCopilot(Settings(audit_path=tmp_path / "audit.jsonl"), LLMConfig())
    original = json.loads((ROOT / "eval/golden.json").read_text(encoding="utf-8"))["policy_questions"]
    for item in original:
        answer = copilot.ask_policy(item["q"])
        actual = answer["cited"][0] if answer["cited"] else None
        assert actual == item["expected"], item["q"]
    assert "toi_da" in lexical_terms("tối đa")
    assert "toi_thieu" in lexical_terms("tối thiểu")
    assert "the" in lexical_terms("thẻ tín dụng")


def test_failed_qdrant_startup_uses_bm25_and_does_not_expose_secrets(monkeypatch):
    def unavailable(**kwargs):
        raise ConnectionError("secret connection detail")

    monkeypatch.setattr(retrieval, "QdrantHybridIndex", unavailable)
    policy = PolicyIndex(POLICY, qdrant_url="http://unavailable")
    assert policy.backend == "bm25-memory"
    assert policy.search("Thu nhập tối thiểu?")[0][0].clause_id == "4.1"
    assert policy.status()["error"] == "ConnectionError"
    assert "secret" not in str(policy.status())


def test_runtime_failure_switches_score_scale_and_returns_bm25(monkeypatch, tmp_path):
    class BrokenIndex:
        def __init__(self, **kwargs):
            pass

        def search(self, *args):
            raise TimeoutError("connection detail")

        def status(self):
            return {}

    monkeypatch.setattr(retrieval, "QdrantHybridIndex", BrokenIndex)
    copilot = CreditCopilot(Settings(qdrant_url="http://unavailable", audit_path=tmp_path / "audit.jsonl"), LLMConfig())
    assert copilot.policy.backend == "qdrant-hybrid"
    answer = copilot.ask_policy("Thu nhập tối thiểu bao nhiêu?")
    assert answer["cited"] == ["4.1"] and answer["retrieval_backend"] == "bm25-memory"
    assert copilot.policy.min_score == 1.0


@pytest.fixture()
def qdrant_prefix():
    url = os.getenv("TEST_QDRANT_URL")
    if not url:
        pytest.skip("Set TEST_QDRANT_URL for real Qdrant and local embedding integration tests")
    from qdrant_client import QdrantClient

    prefix = "test_credit_" + uuid.uuid4().hex
    client = QdrantClient(url=url, timeout=5)
    try:
        yield url, prefix
    finally:
        # Delete only collections created under this test's unique prefix.
        for collection in client.get_collections().collections:
            if collection.name.startswith(prefix + "_"):
                client.delete_collection(collection.name)
        client.close()


def test_real_hybrid_answers_and_indexes_dense_and_sparse(qdrant_prefix, tmp_path):
    url, prefix = qdrant_prefix
    copilot = CreditCopilot(Settings(qdrant_url=url, qdrant_prefix=prefix, audit_path=tmp_path / "audit.jsonl"), LLMConfig())
    assert copilot.policy.backend == "qdrant-hybrid", copilot.policy.status()
    hybrid = copilot.policy.hybrid
    collection = hybrid.client.get_collection(hybrid.collection)
    assert "dense" in collection.config.params.vectors
    assert "bm25" in collection.config.params.sparse_vectors
    assert hybrid.client.count(hybrid.collection, exact=True).count == 19
    original = json.loads((ROOT / "eval/golden.json").read_text(encoding="utf-8"))["policy_questions"]
    extra = json.loads((ROOT / "eval/rag_questions.json").read_text(encoding="utf-8"))
    for item in [*original, *extra]:
        answer = copilot.ask_policy(item["q"])
        actual = answer["cited"][0] if answer["cited"] else None
        assert actual in item.get("accepted", [item["expected"]]), item["q"]
        assert answer["retrieval_backend"] == "qdrant-hybrid"
    assert hybrid.client.count(hybrid.collection, exact=True).count == 19


def test_same_snapshot_reuses_index_changed_policy_uses_new_collection(qdrant_prefix, tmp_path, monkeypatch):
    url, prefix = qdrant_prefix
    first = PolicyIndex(POLICY, qdrant_url=url, qdrant_prefix=prefix)
    assert first.hybrid is not None, first.status()

    def no_reembedding(*args, **kwargs):
        raise AssertionError("Unchanged snapshot should not need embeddings during startup")

    with monkeypatch.context() as patch:
        patch.setattr(retrieval, "_embedder", no_reembedding)
        same = PolicyIndex(POLICY, qdrant_url=url, qdrant_prefix=prefix)
        assert same.backend == "qdrant-hybrid", same.status()
        assert same.hybrid.collection == first.hybrid.collection
    changed_path = tmp_path / "policy.md"
    changed_path.write_text(POLICY.read_text(encoding="utf-8").replace("8.000.000", "9.000.000"), encoding="utf-8")
    changed = PolicyIndex(changed_path, qdrant_url=url, qdrant_prefix=prefix)
    assert changed.hybrid.collection != first.hybrid.collection
    hits = changed.search("Thu nhập tối thiểu bao nhiêu?")
    assert hits[0][0].clause_id == "4.1" and "9.000.000" in hits[0][0].text


def test_payload_mismatch_is_rejected_and_falls_back(qdrant_prefix):
    url, prefix = qdrant_prefix
    policy = PolicyIndex(POLICY, qdrant_url=url, qdrant_prefix=prefix)
    from qdrant_client import models

    policy.hybrid.client.set_payload(
        policy.hybrid.collection, payload={"text": "Unreviewed policy content"},
        points=models.FilterSelector(filter=models.Filter()), wait=True,
    )
    hits = policy.search("DTI tối đa là bao nhiêu?")
    assert policy.backend == "bm25-memory"
    assert hits[0][0].clause_id == "5.3" and "Unreviewed" not in hits[0][0].text
