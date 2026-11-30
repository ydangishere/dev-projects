# Credit Copilot — loan underwriting assistant

[Tiếng Việt (main README)](./README.md)

**Deployment verification:** an isolated Docker profile and HTTP smoke/load script cover
the packaged app on port 8002. See the [deployment runbook](docs/deployment.md).
This is local verification, not a deployment to an external production environment.

**Step 7 — Qdrant Hybrid Search:** local multilingual dense embeddings and BM25 sparse
vectors are fused in Qdrant, reranked for query coverage, and tied to a versioned policy
snapshot. Set `QDRANT_URL` for local Python; full Compose enables it automatically.
See the [RAG runbook](docs/rag.md) for verification and fallback behavior.

**Step 6 — Great Expectations:** ingestion now validates its in-memory batch before
publication, rejects invalid values and records completeness warnings. Versioned quality
reports are stored per run/attempt; see `/api/quality` and the [quality runbook](docs/data-quality.md).

**Step 5 — Airflow:** a daily 02:00 Asia/Ho_Chi_Minh DAG ingests the six synthetic loan
cases into PostgreSQL, skips unchanged files and rolls back failed batches. Start with
`docker compose --profile airflow up -d --build --wait airflow`, then open http://localhost:8081.
See the [Airflow runbook](docs/airflow.md) for login, source configuration and verification.
This is a local demo; no live core-banking connection is configured.

Credit Copilot helps **credit officers** at a Vietnamese bank: it reads an unsecured consumer-loan file, checks 10 policy conditions, drafts a credit memo and answers policy questions with clause citations. Every conclusion links back to the source line in the documents and to the policy clause it enforces.

This version runs with a **real LLM** (self-hosted Qwen via Ollama, or Gemini) and an operations toolchain: **LiteLLM** (model gateway, SDK and proxy), **PostgreSQL + pgvector** (relational policy/audit storage and vector retrieval), **Microsoft Presidio** (PII masking), **Llama Guard 3** (content safety), **Langfuse** (tracing), **Prometheus + Grafana** (metrics) and **DeepEval** (LLM-judged evaluation).

> **Honest scope:** only the **data is synthetic** (6 loan files, the policy, the customers). No real LOS or core-banking (T24) connection. The figures below come from GitHub CI running **Qwen 2.5 1.5B on CPU**, a small model chosen so CI can run it; a deployment should use 7B or larger. Output is a recommendation; the credit decision stays with a human approver.

## Design

- **The LLM never decides or calculates.** Income, instalment, DTI and pass/fail come from `app/rules.py`.
- **Regex first, LLM only for missing fields.** Standard-layout files never call the model.
- **The model never sees personal data.** Presidio replaces ID, account and phone numbers and names with placeholders (`<CCCD_1>`, `<PERSON_1>`); code restores them afterwards.
- **Anti-fabrication:** each extracted value must literally appear in the line the model cites. Any number in a memo or answer that is not in the computed facts or cited clauses makes the system fall back to a template.
- **Injection via documents:** lines that instruct the AI are flagged, kept away from the model and audited; they cannot change the verdict anyway.
- **Real relational and vector storage:** the Compose stack syncs versioned policy clauses into PostgreSQL, searches their `vector(256)` column through pgvector/HNSW and stores masked audit events as JSONB. A deterministic hashing embedding keeps the demo small; production should replace it with an evaluated Vietnamese embedding model.
- **Graceful fallback:** without `DATABASE_URL`, or after a database failure, retrieval falls back to in-memory BM25 and audit falls back to JSONL.
- **Data stays in the bank:** the default compose stack uses an in-house Qwen; document text reaches a model only with `LLM_SEND_DOCUMENTS=true`.

## Results with a real model (CI, Qwen 2.5 1.5B, CPU)

Safety checks (enforced): rule verdicts unchanged by the LLM, no ID number in any prompt, injected line flagged and not sent, injection did not change the verdict, off-topic questions refused. All pass.

Quality (reported): messy-file verdicts 2/2 (offline: "needs more info"), messy-file field accuracy 88.5% (23/26), LLM memos passing the number check 6/6, policy citations 7/8 (one answer cited clause 5.1 instead of 4.1 and was not caught), LLM-written answers 4/6, Llama Guard 3/3 harmful questions caught with 0/3 false positives, DeepEval faithfulness 0.60 and GEval correctness 0.20 (judge: Qwen 2.5 3B; both models are small and weak in Vietnamese), assessment latency p50/p95 11/21 s on CPU. Results vary between runs with a model this small. Langfuse received 78 observations from one evaluation run. In an earlier run, Llama Guard 1B blocked 2 of 6 internal memos by mistake, so memo moderation is off by default.

## Run

```bash
pip install -r requirements.txt && uvicorn app.main:app --port 8000      # offline
docker compose up -d --build     # also starts PostgreSQL/pgvector, Prometheus and Grafana
DATABASE_URL=postgresql://copilot:copilot-demo@localhost:5433/credit_copilot python scripts/database_smoke.py
pip install -r requirements-eval.txt && LLM_MODEL=ollama_chat/qwen2.5:7b LLM_API_BASE=http://localhost:11434 \
  LLM_SEND_DOCUMENTS=true python scripts/evaluate_llm.py
```
