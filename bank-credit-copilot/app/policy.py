"""Versioned policy retrieval using Qdrant hybrid, pgvector, or offline BM25."""

from __future__ import annotations

import hashlib
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from .textutil import norm, tokens

if TYPE_CHECKING:
    from .database import PostgresStore

STOPWORDS = {
    "va", "cua", "cac", "la", "co", "duoc", "cho", "khi", "theo", "tai", "voi", "trong",
    "mot", "nhung", "thi", "de", "tu", "den", "khong", "phai", "bang", "hoac", "neu", "nay",
    # question words and generic qualifiers that appear in many clauses
    "bao", "nhieu", "gi", "nao", "toi", "da", "muon", "can", "minh", "a", "oi",
}

# Tiny domain synonym list: lexical search cannot know that "thâm niên" means
# "thời gian công tác". A vector/embedding retriever removes the need for this list.
SYNONYMS = {
    "tham nien": "thoi gian cong tac",
    "lam viec": "cong tac",
    "het han": "hieu luc",
    "can cuoc": "cccd",
    "giay to": "ho so",
    "tra gop": "tra no",
    "no hien tai": "nghia vu tra no",
    "luong toi thieu": "thu nhap toi thieu",
}


def lexical_terms(text: str) -> list[str]:
    """Keep minimum/maximum phrases that would otherwise disappear as stop words."""
    words = tokens(text)
    terms = [word for word in words if word not in STOPWORDS]
    terms.extend(f"{left}_{right}" for left, right in zip(words, words[1:], strict=False)
                 if (left, right) in {("toi", "thieu"), ("toi", "da")})
    return terms


@dataclass
class Clause:
    clause_id: str      # e.g. "5.3" or "Điều 2"
    article: str        # e.g. "Điều 5. Điều kiện về khoản vay"
    text: str

    def to_dict(self) -> dict:
        return {"clause_id": self.clause_id, "article": self.article, "text": self.text}


class PolicyIndex:
    def __init__(self, path: Path, database: PostgresStore | None = None, *, qdrant_url: str = "",
                 qdrant_api_key: str = "", qdrant_prefix: str = "credit_policy", embedding_model: str = "",
                 embedding_cache_dir: str = "data/embeddings"):
        self.path = path
        raw = path.read_text(encoding="utf-8")
        version = re.search(r"Phiên bản:\s*([^\s—]+)", raw)
        self.version = version.group(1) if version else "unknown"
        self.clauses = self._parse(raw)
        self.database = database
        self.database_error: str | None = None
        self.hybrid = None
        self.qdrant_configured = bool(qdrant_url)
        self.qdrant_error: str | None = None
        self._docs = [lexical_terms(f"{c.article} {c.text}") for c in self.clauses]
        self._avg_len = sum(map(len, self._docs)) / max(len(self._docs), 1)
        df = Counter(t for doc in self._docs for t in set(doc))
        n = len(self._docs)
        self._idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}
        if self.database:
            try:
                self.database.sync_policy(
                    self.version,
                    hashlib.sha256(raw.encode("utf-8")).hexdigest(),
                    [clause.to_dict() for clause in self.clauses],
                )
            except Exception as exc:  # noqa: BLE001 - retrieval falls back to BM25
                self.database_error = f"{type(exc).__name__}: {str(exc)[:200]}"
        if qdrant_url:
            try:
                from .retrieval import DEFAULT_EMBEDDING_MODEL, QdrantHybridIndex

                self.hybrid = QdrantHybridIndex(
                    url=qdrant_url, api_key=qdrant_api_key, prefix=qdrant_prefix, version=self.version,
                    source_hash=hashlib.sha256(raw.encode("utf-8")).hexdigest(),
                    clauses=[c.to_dict() for c in self.clauses], documents=self._docs, idf=self._idf,
                    model_name=embedding_model or DEFAULT_EMBEDDING_MODEL, cache_dir=embedding_cache_dir,
                )
            except Exception as exc:  # noqa: BLE001 - report degradation without exposing connection details
                self.qdrant_error = type(exc).__name__

    @staticmethod
    def _parse(raw: str) -> list[Clause]:
        clauses: list[Clause] = []
        article = ""
        buffer: list[str] = []

        def flush() -> None:
            text = " ".join(buffer).strip()
            if article and text:
                number = re.match(r"Điều (\d+)", article)
                clauses.append(Clause(f"Điều {number.group(1)}" if number else article, article, text))
            buffer.clear()

        for line in raw.splitlines():
            stripped = line.strip()
            if stripped.startswith("## "):
                flush()
                article = stripped[3:].strip()
            elif re.match(r"^\d+\.\d+\.\s", stripped):
                flush()
                clause_id, text = stripped.split(" ", 1)
                clauses.append(Clause(clause_id.rstrip("."), article, text.strip()))
            elif stripped and article and not stripped.startswith(">"):
                buffer.append(stripped)
        flush()
        return clauses

    def coverage(self, query: str, clause: Clause) -> float:
        """IDF-weighted query coverage; missing specific terms matter more than generic overlap."""
        terms = self.query_terms(query)
        if not terms:
            return 0.0
        words = set(lexical_terms(f"{clause.article} {clause.text}"))
        unknown_weight = max(self._idf.values(), default=1.0)
        weights = {term: self._idf.get(term, unknown_weight) for term in terms}
        return sum(weight for term, weight in weights.items() if term in words) / sum(weights.values())

    def get(self, clause_id: str) -> Clause | None:
        return next((c for c in self.clauses if c.clause_id == clause_id), None)

    def query_terms(self, query: str) -> list[str]:
        normalised = norm(query)
        expanded = " ".join([normalised, *(extra for key, extra in SYNONYMS.items() if key in normalised)])
        return list(dict.fromkeys(lexical_terms(expanded)))

    @property
    def backend(self) -> str:
        if self.qdrant_configured:
            return "qdrant-hybrid" if self.hybrid and not self.qdrant_error else "bm25-memory"
        return "postgresql+pgvector" if self.database and not self.database_error else "bm25-memory"

    @property
    def min_score(self) -> float:
        if self.backend == "qdrant-hybrid":
            return 0.0  # rank-fusion scores are not calibrated relevance probabilities
        return 0.05 if self.backend == "postgresql+pgvector" else 1.0

    def status(self) -> dict:
        return {"backend": self.backend, "version": self.version, "clauses": len(self.clauses),
                "error": self.qdrant_error if self.qdrant_configured else self.database_error,
                "qdrant_configured": self.qdrant_configured,
                "rerank": "idf-weighted-query-coverage" if self.backend == "qdrant-hybrid" else None,
                "hybrid": self.hybrid.status() if self.hybrid else None}

    def search(self, query: str, k: int = 3, k1: float = 1.5, b: float = 0.75) -> list[tuple[Clause, float]]:
        if k <= 0:
            return []
        if self.qdrant_configured:
            if self.hybrid and not self.qdrant_error:
                try:
                    rows = self.hybrid.search(query, self.query_terms(query), max(20, k))
                    hits = [(Clause(row["clause_id"], row["article"], row["text"]), row["score"]) for row in rows]
                    # Favor clauses covering the question's specific terms over generic semantic similarity.
                    hits = [(clause, round(score * self.coverage(query, clause), 6)) for clause, score in hits]
                    return sorted(hits, key=lambda hit: hit[1], reverse=True)[:k]
                except Exception as exc:  # noqa: BLE001
                    self.qdrant_error = type(exc).__name__
            return self._search_bm25(query, k, k1, b)
        if self.database and not self.database_error:
            try:
                expanded_query = " ".join(self.query_terms(query))
                rows = self.database.search_policy(self.version, expanded_query, k)
                return [(Clause(row["clause_id"], row["article"], row["text"]), row["score"]) for row in rows]
            except Exception as exc:  # noqa: BLE001 - a database outage must not stop underwriting
                self.database_error = f"{type(exc).__name__}: {str(exc)[:200]}"
        return self._search_bm25(query, k, k1, b)

    def _search_bm25(self, query: str, k: int = 3, k1: float = 1.5,
                     b: float = 0.75) -> list[tuple[Clause, float]]:
        terms = self.query_terms(query)
        scored = []
        for clause, doc in zip(self.clauses, self._docs, strict=True):
            tf = Counter(doc)
            score = 0.0
            for term in terms:
                if term not in tf:
                    continue
                freq = tf[term]
                score += self._idf[term] * freq * (k1 + 1) / (
                    freq + k1 * (1 - b + b * len(doc) / self._avg_len))
            if score > 0:
                scored.append((clause, round(score, 3)))
        scored.sort(key=lambda item: item[1], reverse=True)
        return scored[:k]
