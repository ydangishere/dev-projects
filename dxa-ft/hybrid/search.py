"""Offline TF-IDF + latent semantic analysis, with exact cosine vector search.

LSA is corpus-trained, not a pretrained multilingual sentence encoder. Report
its measured retrieval quality separately from generative model quality.
"""
import json
import re
from pathlib import Path

import numpy as np
from scipy import sparse
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.decomposition import TruncatedSVD
from sklearn.preprocessing import normalize as unit

from .common import fold, load_lines, read_json, write_json, sha


def normalize_vectors(values):
    """Discard numerical null-space noise; normalize all meaningful projections."""
    values = np.asarray(values, dtype=np.float32)
    norms = np.linalg.norm(values, axis=1, keepdims=True)
    return np.divide(values, norms, out=np.zeros_like(values), where=norms > 1e-6)


def searchable_text(chunk):
    return (chunk.get('question', '') + '\n') * 2 + chunk['text']


def build_index(release):
    release = Path(release)
    target = release / 'index'
    target.mkdir(exist_ok=False)
    chunks = load_lines(release / 'chunks.jsonl')
    docs, lookup = [], {}
    for chunk in chunks:
        # Only exact text AND reliability/QA identity are deduplicated in index.
        key = (chunk['text'], chunk['status'], chunk.get('question'), chunk.get('answer'))
        if key not in lookup:
            lookup[key] = len(docs)
            docs.append({'text': searchable_text(chunk), 'chunk_ids': []})
        docs[lookup[key]]['chunk_ids'].append(chunk['chunk_id'])
    vectorizer = TfidfVectorizer(preprocessor=fold, ngram_range=(1, 2), max_features=60000,
                                 sublinear_tf=True, dtype=np.float32, token_pattern=r'(?u)\b\w+\b')
    lexical = vectorizer.fit_transform(d['text'] for d in docs)
    n_components = min(96, lexical.shape[0] - 1, lexical.shape[1] - 1)
    svd = TruncatedSVD(n_components=n_components, n_iter=7, random_state=42)
    vectors = normalize_vectors(svd.fit_transform(lexical))
    if not np.isfinite(vectors).all():
        raise ValueError('Nonfinite embeddings')
    # No pickle loading in serving process.
    sparse.save_npz(target / 'lexical.npz', lexical)
    np.save(target / 'vectors.npy', vectors, allow_pickle=False)
    np.save(target / 'components.npy', svd.components_, allow_pickle=False)
    np.save(target / 'idf.npy', vectorizer.idf_, allow_pickle=False)
    write_json(target / 'vocabulary.json', {k: int(v) for k, v in vectorizer.vocabulary_.items()})
    write_json(target / 'documents.json', [{'chunk_ids': d['chunk_ids']} for d in docs])
    config = {'backend': 'local_tfidf_lsa_exact_cosine', 'dimensions': n_components,
              'ngram_range': [1, 2], 'seed': 42, 'max_features': 60000, 'sublinear_tf': True,
              'preprocessor': 'Vietnamese accent folding + Unicode NFC + lowercase',
              'lexical_weight': 0.65, 'semantic_weight': 0.35, 'chunks': len(chunks),
              'indexed_vectors': len(docs), 'vocabulary_size': len(vectorizer.vocabulary_),
              'explained_variance_ratio': float(svd.explained_variance_ratio_.sum()),
              'finite_vectors': bool(np.isfinite(vectors).all()),
              'zero_vectors': int((np.linalg.norm(vectors, axis=1) == 0).sum()),
              'zero_projection_policy': 'norm <= 1e-6 maps to zero; lexical search and chunk lookup remain available',
              'corpus_sha256': sha(release / 'chunks.jsonl'),
              'training_data': 'eligible non-heldout retrieval corpus only; no model API',
              'limitations': 'Corpus-specific LSA; no pretrained semantic encoder. Zero-token metadata remains retained and linked.'}
    config['artifact_sha256'] = {p.name: sha(p) for p in target.iterdir() if p.is_file()}
    write_json(target / 'config.json', config)
    return config


class SearchIndex:
    def __init__(self, release):
        self.release = Path(release)
        target = self.release / 'index'
        self.config = read_json(target / 'config.json')
        if sha(self.release / 'chunks.jsonl') != self.config['corpus_sha256']:
            raise ValueError('Index/corpus integrity mismatch')
        for name, digest in self.config['artifact_sha256'].items():
            if sha(target / name) != digest:
                raise ValueError('Index artifact integrity mismatch: ' + name)
        self.chunks = {r['chunk_id']: r for r in load_lines(self.release / 'chunks.jsonl')}
        self.docs = read_json(target / 'documents.json')
        self.lexical = sparse.load_npz(target / 'lexical.npz')
        self.vectors = np.load(target / 'vectors.npy', allow_pickle=False, mmap_mode='r')
        self.components = np.load(target / 'components.npy', allow_pickle=False, mmap_mode='r')
        self.vectorizer = TfidfVectorizer(preprocessor=fold, ngram_range=(1, 2), sublinear_tf=True,
            dtype=np.float32, token_pattern=r'(?u)\b\w+\b', vocabulary=read_json(target / 'vocabulary.json'))
        self.vectorizer.idf_ = np.load(target / 'idf.npy', allow_pickle=False)
        self.blocked = set(read_json(self.release / 'retention_manifest.json')['excluded_source_groups'])
        if any(r.get('video_id') in self.blocked or
               any(v in r['source_id'] or v in r.get('evidence_source', '') for v in self.blocked)
               for r in self.chunks.values()):
            raise ValueError('Held-out group in index')

    def search(self, question, top_k=5, reviewed_only=False):
        """Return ranked matches; None scans all matches for internal safety checks."""
        if top_k is not None and top_k < 1:
            raise ValueError('top_k must be positive or None')
        q = self.vectorizer.transform([question])
        if q.nnz == 0:
            return []
        qdense = normalize_vectors(q @ self.components.T)
        semantic = (self.vectors @ qdense[0]).clip(0, 1)
        lexical = (self.lexical @ q.T).toarray().ravel()
        scores = self.config['lexical_weight'] * lexical + self.config['semantic_weight'] * semantic
        hits = []
        for i in np.argsort(-scores):
            if scores[i] <= 0:
                break
            ids = self.docs[int(i)]['chunk_ids']
            chunk = self.chunks[ids[0]]
            if reviewed_only and chunk['kind'] != 'reviewed_qa':
                continue
            references = [{k: self.chunks[c].get(k) for k in
                          ['chunk_id', 'source_id', 'source_sha256', 'pointer', 'video_id', 'timestamps',
                           'char_start', 'char_end', 'evidence_source', 'evidence_source_sha256', 'review_provenance']} for c in ids]
            hits.append({'score': round(float(scores[i]), 6), 'lexical_score': round(float(lexical[i]), 6),
                         'semantic_score': round(float(semantic[i]), 6), 'chunk': chunk, 'sources': references})
            if top_k is not None and len(hits) == top_k:
                break
        return hits
