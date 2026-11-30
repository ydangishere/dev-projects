"""Qdrant dense + BM25 sparse retrieval, fused server-side with reciprocal ranks."""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from collections import Counter
from functools import lru_cache

DEFAULT_EMBEDDING_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
INDEX_VERSION = "1"


@lru_cache(maxsize=2)
def _embedder(model_name: str, cache_dir: str):
    from fastembed import TextEmbedding

    return TextEmbedding(model_name, cache_dir=cache_dir, threads=2, providers=["CPUExecutionProvider"])


class QdrantHybridIndex:
    def __init__(self, *, url: str, api_key: str, prefix: str, version: str, source_hash: str,
                 clauses: list[dict], documents: list[list[str]], idf: dict[str, float],
                 model_name: str = DEFAULT_EMBEDDING_MODEL, cache_dir: str):
        from fastembed import TextEmbedding
        from qdrant_client import QdrantClient, models
        from qdrant_client.http.exceptions import UnexpectedResponse

        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,63}", prefix):
            raise ValueError("Invalid Qdrant collection prefix")
        supported = {item["model"]: item["dim"] for item in TextEmbedding.list_supported_models()}
        if model_name not in supported:
            raise ValueError("Embedding model is not supported by FastEmbed")
        self.model_name, self.cache_dir = model_name, cache_dir
        self.version, self.source_hash = version, source_hash
        self.client = QdrantClient(url=url, api_key=api_key or None, timeout=5)
        self.vocabulary = {word: i for i, word in enumerate(sorted(idf))}
        signature = json.dumps([INDEX_VERSION, version, source_hash, model_name, documents], ensure_ascii=False)
        self.collection = f"{prefix}_{hashlib.sha256(signature.encode()).hexdigest()[:20]}"
        self.clauses = {c["clause_id"]: c for c in clauses}
        # Each policy/model/tokenization snapshot has its own immutable collection.
        if not self.client.collection_exists(self.collection):
            try:
                self.client.create_collection(
                    self.collection,
                    vectors_config={"dense": models.VectorParams(size=supported[model_name], distance=models.Distance.COSINE)},
                    sparse_vectors_config={"bm25": models.SparseVectorParams()},
                )
            except UnexpectedResponse as exc:
                if exc.status_code != 409:
                    raise
        if self.client.count(self.collection, exact=True).count != len(clauses):
            dense = list(_embedder(model_name, cache_dir).embed([f"{c['article']} {c['text']}" for c in clauses]))
            avg_len = sum(map(len, documents)) / max(len(documents), 1)
            points = []
            for clause, doc, vector in zip(clauses, documents, dense, strict=True):
                weights = {self.vocabulary[word]: idf[word] * freq * 2.5 / (
                    freq + 1.5 * (0.25 + 0.75 * len(doc) / avg_len)) for word, freq in Counter(doc).items()}
                points.append(models.PointStruct(
                    id=str(uuid.uuid5(uuid.NAMESPACE_URL, self.collection + ":" + clause["clause_id"])),
                    vector={"dense": vector.tolist(), "bm25": models.SparseVector(
                        indices=sorted(weights), values=[weights[i] for i in sorted(weights)],
                    )},
                    payload={**clause, "version": version, "source_hash": source_hash},
                ))
            self.client.upsert(self.collection, points=points, wait=True)
        if self.client.count(self.collection, exact=True).count != len(clauses):
            raise RuntimeError("Qdrant policy snapshot is incomplete")

    def search(self, question: str, terms: list[str], k: int) -> list[dict]:
        from qdrant_client import models

        query_vector = next(_embedder(self.model_name, self.cache_dir).query_embed(question)).tolist()
        indexes = sorted({self.vocabulary[word] for word in terms if word in self.vocabulary})
        snapshot = models.Filter(must=[
            models.FieldCondition(key="version", match=models.MatchValue(value=self.version)),
            models.FieldCondition(key="source_hash", match=models.MatchValue(value=self.source_hash)),
        ])
        prefetch = []
        weights = []
        if indexes:
            prefetch.append(models.Prefetch(
                query=models.SparseVector(indices=indexes, values=[1.0] * len(indexes)),
                using="bm25", filter=snapshot, limit=max(20, k),
            ))
            weights.append(2.0)
        prefetch.append(models.Prefetch(query=query_vector, using="dense", filter=snapshot, limit=max(20, k)))
        weights.append(1.0)
        hits = self.client.query_points(
            self.collection, prefetch=prefetch, query=models.RrfQuery(rrf=models.Rrf(k=2, weights=weights)),
            with_payload=True, limit=k,
        ).points
        results = []
        for hit in hits:
            payload = hit.payload or {}
            expected = self.clauses.get(payload.get("clause_id"))
            if (not expected or any(payload.get(key) != expected[key] for key in ("article", "text"))
                    or payload.get("source_hash") != self.source_hash or payload.get("version") != self.version):
                raise RuntimeError("Qdrant returned a clause outside the current policy snapshot")
            results.append({**expected, "score": round(float(hit.score), 6)})
        return results

    def status(self) -> dict:
        return {"collection": self.collection, "embedding_model": self.model_name,
                "fusion": "weighted-rrf", "lexical_weight": 2, "dense_weight": 1}
