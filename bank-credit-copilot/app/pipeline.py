"""End-to-end flow: documents → extraction → rules → memo → audit, plus policy Q&A."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from .audit import AuditLog
from .database import PostgresStore
from .documents import Document, DocumentError, load_document
from .extraction import extract
from .guard import moderate
from .llm import LLMConfig, LLMError, complete_json
from .memo import llm_narrative, numbers_in
from .observability import ASSESSMENT_SECONDS, ASSESSMENTS, FALLBACKS, POLICY_QUESTIONS, flush_traces, timer, traced
from .pii import Masker, mask_for_log
from .policy import PolicyIndex
from .rules import VERDICTS, evaluate
from .textutil import mask_id, today

ROOT = Path(__file__).resolve().parents[1]
SAMPLE_AS_OF = date(2026, 11, 26)  # the synthetic documents are dated relative to this day
MIN_QUERY_COVERAGE = 0.5


@dataclass
class Settings:
    policy_path: Path = ROOT / "policies" / "consumer_loan_policy.md"
    samples_dir: Path = ROOT / "samples"
    audit_path: Path = ROOT / "data" / "audit.jsonl"
    database_url: str = ""
    qdrant_url: str = ""
    qdrant_api_key: str = ""
    qdrant_prefix: str = "credit_policy"
    embedding_model: str = ""
    embedding_cache_dir: str = str(ROOT / "data" / "embeddings")
    send_documents_to_llm: bool = False

    @classmethod
    def from_env(cls) -> Settings:
        settings = cls()
        if os.getenv("AUDIT_PATH"):
            settings.audit_path = Path(os.environ["AUDIT_PATH"])
        settings.database_url = os.getenv("DATABASE_URL", "").strip()
        settings.qdrant_url = os.getenv("QDRANT_URL", "").strip()
        settings.qdrant_api_key = os.getenv("QDRANT_API_KEY", "").strip()
        settings.qdrant_prefix = os.getenv("QDRANT_COLLECTION_PREFIX", "credit_policy").strip()
        settings.embedding_model = os.getenv("EMBEDDING_MODEL", "").strip()
        settings.embedding_cache_dir = os.getenv("EMBEDDING_CACHE_DIR", settings.embedding_cache_dir)
        settings.send_documents_to_llm = os.getenv("LLM_SEND_DOCUMENTS", "false").lower() == "true"
        return settings


class CreditCopilot:
    def __init__(self, settings: Settings | None = None, llm: LLMConfig | None = None):
        self.settings = settings or Settings.from_env()
        self.llm = llm or LLMConfig.from_env()
        self.database: PostgresStore | None = None
        self.database_error: str | None = None
        if self.settings.database_url:
            try:
                self.database = PostgresStore(self.settings.database_url)
            except Exception as exc:  # noqa: BLE001 - preserve the offline fallback
                self.database_error = f"{type(exc).__name__}: {str(exc)[:200]}"
        self.policy = PolicyIndex(
            self.settings.policy_path, self.database, qdrant_url=self.settings.qdrant_url,
            qdrant_api_key=self.settings.qdrant_api_key, qdrant_prefix=self.settings.qdrant_prefix,
            embedding_model=self.settings.embedding_model, embedding_cache_dir=self.settings.embedding_cache_dir,
        )
        self.audit = AuditLog(self.settings.audit_path, self.database)

    def storage_status(self) -> dict:
        database = {"configured": bool(self.settings.database_url), "connected": False,
                    "engine": None, "error": self.database_error}
        if self.database:
            try:
                database.update(self.database.status())
            except Exception as exc:  # noqa: BLE001 - health still reports fallback state
                database["error"] = f"{type(exc).__name__}: {str(exc)[:200]}"
        return {"database": database, "policy": self.policy.status(), "audit": self.audit.status()}

    # ---- samples -------------------------------------------------------------------
    def list_samples(self) -> list[dict]:
        index = self.settings.samples_dir / "cases.json"
        return json.loads(index.read_text(encoding="utf-8")) if index.exists() else []

    def sample_files(self, case_id: str) -> list[tuple[str, bytes]]:
        case = next((c for c in self.list_samples() if c["case_id"].lower() == case_id.lower()), None)
        if not case:
            raise KeyError(case_id)
        folder = self.settings.samples_dir / case["folder"]
        return [(p.name, p.read_bytes()) for p in sorted(folder.glob("*.pdf"))]

    def assess_sample(self, case_id: str) -> dict:
        return self.assess_files(self.sample_files(case_id), as_of=SAMPLE_AS_OF, case_id=case_id.upper())

    # ---- assessment ----------------------------------------------------------------
    def assess_files(self, files: list[tuple[str, bytes]], as_of: date | None = None,
                     case_id: str = "UPLOAD") -> dict:
        with timer(ASSESSMENT_SECONDS):
            result = self._assess(files, as_of or today(), case_id)
        ASSESSMENTS.labels(verdict=result["verdict"]).inc()
        flush_traces()
        return result

    @traced("credit-assessment")
    def _assess(self, files: list[tuple[str, bytes]], as_of: date, case_id: str) -> dict:
        documents: list[Document] = []
        errors: list[str] = []
        for name, content in files:
            try:
                documents.append(load_document(name, content))
            except DocumentError as exc:
                errors.append(str(exc))
        extraction = extract(documents, self.llm, self.settings.send_documents_to_llm)
        extraction.warnings.extend(errors)
        facts, rules, verdict = evaluate(extraction, as_of)
        application = {k: extraction.value("loan_application", k)
                       for k in ("requested_amount", "term_months", "purpose")}
        clauses = {r.clause_id: self.policy.get(r.clause_id) for r in rules}
        narrative = llm_narrative(self.llm, application, facts, rules, verdict,
                                  [c.text for c in clauses.values() if c])
        rule_dicts = []
        for rule in rules:
            item = rule.to_dict()
            clause = clauses.get(rule.clause_id)
            item["clause_text"] = clause.text if clause else None
            rule_dicts.append(item)
        applicant = extraction.value("cccd", "full_name") or extraction.value("loan_application", "full_name")
        audit_id = self.audit.write("credit_assessment", {
            "case_id": case_id,
            "as_of": as_of.isoformat(),
            "applicant_id": mask_id(extraction.value("cccd", "id_number")),
            "documents": [{"file": d.filename, "type": d.doc_type, "sha256": d.sha256[:16]} for d in documents],
            "provider": self.llm.provider,
            "model": self.llm.model or None,
            "llm_fields": sorted(f"{dt}.{k}" for dt, fs in extraction.fields.items()
                                 for k, ev in fs.items() if ev.method == "llm"),
            "narrative_source": narrative["source"],
            "narrative_fallback": narrative.get("fallback_reason"),
            "security_flags": len(extraction.security_flags),
            "pii_masked": extraction.pii.get("masked", {}),
            "policy_version": self.policy.version,
            "rule_status": {r.rule_id: r.status for r in rules},
            "verdict": verdict,
        })
        return {
            "case_id": case_id,
            "applicant": applicant,
            "applicant_id_masked": mask_id(extraction.value("cccd", "id_number")),
            "as_of": as_of.isoformat(),
            "verdict": verdict,
            "verdict_label": VERDICTS[verdict],
            "facts": facts.to_dict(),
            "rules": rule_dicts,
            "narrative": narrative,
            "extraction": extraction.to_dict(),
            "policy_version": self.policy.version,
            "provider": self.llm.provider,
            "model": self.llm.model or None,
            "audit_id": audit_id,
            "disclaimer": "Kết quả chỉ mang tính đề xuất. Quyết định cuối cùng thuộc cấp phê duyệt (Điều 6.4).",
        }

    # ---- policy Q&A (RAG) ----------------------------------------------------------
    def ask_policy(self, question: str) -> dict:
        result = self._ask(question.strip()[:500])
        POLICY_QUESTIONS.labels(outcome=result["source"] if result["source"] in {"refusal", "extractive", "blocked"}
                                else "llm").inc()
        flush_traces()
        return result

    @traced("policy-question")
    def _ask(self, question: str) -> dict:
        hits = [(c, s) for c, s in self.policy.search(question, k=3) if s >= self.policy.min_score]
        if hits and self.policy.coverage(question, hits[0][0]) < MIN_QUERY_COVERAGE:
            hits = []  # best clause shares too few words with the question: likely off-topic
        sources = [{**c.to_dict(), "score": s} for c, s in hits]
        guard = moderate(question, stage="policy_question") if self.llm.enabled else None
        if guard is not None and not guard.safe:
            answer = {"answer": "Câu hỏi không phù hợp nên không được xử lý.", "cited": [], "source": "blocked",
                      "guard": guard.category}
        elif not hits:
            answer = {"answer": "Không tìm thấy quy định liên quan trong chính sách hiện hành. "
                                "Vui lòng hỏi lại hoặc liên hệ bộ phận quản lý chính sách.",
                      "cited": [], "source": "refusal"}
        else:
            answer = self._answer_from_clauses(question, [c for c, _ in hits])
        self.audit.write("policy_question", {"question": mask_for_log(question), "cited": answer["cited"],
                                             "source": answer["source"], "provider": self.llm.provider,
                                             "fallback": answer.get("fallback_reason")})
        return {**answer, "sources": sources, "policy_version": self.policy.version,
                "retrieval_backend": self.policy.backend}

    def _answer_from_clauses(self, question: str, clauses: list) -> dict:
        top = clauses[0]
        ref = top.clause_id if top.clause_id.startswith("Điều") else f"Điều {top.clause_id}"
        extractive = {"answer": f"Theo {ref} ({top.article}): {top.text}",
                      "cited": [top.clause_id], "source": "extractive"}
        if not self.llm.enabled:
            return extractive
        context = "\n".join(f"[{c.clause_id}] {c.text}" for c in clauses)
        system = ("Trả lời câu hỏi về chính sách cho vay CHỈ dựa trên các điều khoản được cung cấp, bằng tiếng Việt, "
                  "ngắn gọn. Nếu điều khoản không đủ để trả lời, nói rõ là không có thông tin. "
                  "Trả về JSON {\"answer\": str, \"cited\": [mã điều khoản đã dùng, ví dụ \"5.3\"]}.")
        masked_question = Masker().mask(question)  # a typed question may contain an ID or account number

        def fallback(reason: str, code: str) -> dict:
            FALLBACKS.labels(purpose="policy_answer", reason=code).inc()
            return {**extractive, "fallback_reason": reason, "context": context}

        try:
            result = complete_json(self.llm, system, f"Điều khoản:\n{context}\n\nCâu hỏi: {masked_question}",
                                   purpose="policy_answer", max_tokens=400)
        except LLMError as exc:
            return fallback(str(exc), "llm_error")
        valid_ids = {c.clause_id for c in clauses}
        cited = []
        for raw in result.get("cited", []) or []:
            item = str(raw).strip().strip("[]")
            for candidate in (item, item.removeprefix("Điều ").strip(), f"Điều {item}"):
                if candidate in valid_ids and candidate not in cited:
                    cited.append(candidate)
                    break
        text = str(result.get("answer", "")).strip()
        unknown = numbers_in(text) - numbers_in(context + " " + question)
        if not text or not cited:
            return fallback("answer did not cite a retrieved clause", "no_citation")
        if unknown:
            return fallback(f"numbers not in the clauses: {', '.join(sorted(unknown)[:5])}", "ungrounded_number")
        guard = moderate(text, stage="policy_answer")
        if not guard.safe:
            return fallback(f"blocked by safety guard ({guard.category})", "guard")
        return {"answer": text, "cited": cited, "source": self.llm.provider, "model": self.llm.model,
                "context": context}
