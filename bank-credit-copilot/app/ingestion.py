"""Daily, transactional loan-file ingestion. No LLM calls or credit decisions."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from .data_quality import DataQualityError, validate_batch
from .documents import load_document
from .extraction import extract_regex

PIPELINE_VERSION = "1"
MAX_DOCUMENT_BYTES = 10 * 1024 * 1024
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,99}\Z")
NUMERIC_FIELDS = {
    "loan_application": ("requested_amount", "term_months", "existing_monthly_debt"),
    "labor_contract": ("monthly_salary",),
}


class SourceError(ValueError):
    """Invalid or incomplete source; the existing database snapshot must stay intact."""


def _digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def read_source(source_dir: Path) -> tuple[list[dict], str]:
    """Read a complete batch in memory. Never return raw text or identity fields."""
    root = source_dir.resolve(strict=True)
    manifest = root / "cases.json"
    if not manifest.resolve().is_relative_to(root):
        raise SourceError("Manifest must stay inside the source directory")
    entries = json.loads(manifest.read_text(encoding="utf-8"))
    if not isinstance(entries, list) or not entries:
        raise SourceError("Manifest must be a non-empty list")
    cases, seen_ids, seen_folders = [], set(), set()
    for entry in entries:
        if not isinstance(entry, dict):
            raise SourceError("Manifest entries must be objects")
        case_id, folder = entry.get("case_id"), entry.get("folder")
        if not isinstance(case_id, str) or not IDENTIFIER.fullmatch(case_id):
            raise SourceError("Invalid case identifier")
        if not isinstance(folder, str) or not IDENTIFIER.fullmatch(folder):
            raise SourceError("Folder must be a single directory name")
        if case_id.casefold() in seen_ids or folder.casefold() in seen_folders:
            raise SourceError("Duplicate case identifier or folder")
        seen_ids.add(case_id.casefold())
        seen_folders.add(folder.casefold())
        directory = (root / folder).resolve(strict=True)
        if not directory.is_relative_to(root) or not directory.is_dir():
            raise SourceError("Case folder must stay inside the source directory")
        paths = sorted(p for p in directory.iterdir() if p.suffix.lower() in {".pdf", ".txt"})
        if not 1 <= len(paths) <= 8:
            raise SourceError("Each case must contain between 1 and 8 PDF/TXT documents")
        documents, fields, salary_credits = [], {}, []
        for path in paths:
            if not path.resolve(strict=True).is_relative_to(root) or not path.is_file():
                raise SourceError("Document must be a file inside the source directory")
            with path.open("rb") as handle:
                content = handle.read(MAX_DOCUMENT_BYTES + 1)
            document = load_document(path.name, content, max_bytes=MAX_DOCUMENT_BYTES)
            if not any(page.strip() for page in document.pages):
                raise SourceError("Document has no readable text; OCR is not available")
            extracted, credits = extract_regex(document)
            # Explicit allowlist: no names, IDs, account numbers, source text or free text.
            for name in NUMERIC_FIELDS.get(document.doc_type, ()):
                evidence = extracted.get(name)
                if evidence and type(evidence.value) is int:
                    fields.setdefault(document.doc_type, {}).setdefault(name, evidence.value)
            salary_credits.extend({"date": c.date.isoformat(), "amount": c.amount} for c in credits)
            documents.append({"filename": path.name, "sha256": document.sha256,
                              "doc_type": document.doc_type, "pages": len(document.pages), "bytes": len(content)})
        case = {"case_id": case_id, "folder": folder, "documents": documents,
                "fields": fields, "salary_credits": salary_credits}
        case["source_sha256"] = _digest({"version": PIPELINE_VERSION, **case})
        cases.append(case)
    cases.sort(key=lambda c: c["case_id"])
    return cases, _digest([(c["case_id"], c["source_sha256"]) for c in cases])


class IngestionStore:
    """Separate ingestion tables in the application DB; fail closed on database errors."""

    def __init__(self, database_url: str):
        if not database_url:
            raise ValueError("DATABASE_URL is required for ingestion")
        self.database_url = database_url

    def connect(self):
        import psycopg

        return psycopg.connect(self.database_url, connect_timeout=5)

    def initialize(self) -> None:
        with self.connect() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS ingestion_runs (
                    source_name TEXT NOT NULL, run_id TEXT NOT NULL,
                    status TEXT NOT NULL CHECK (status IN ('running', 'success', 'failed')),
                    attempts INTEGER NOT NULL DEFAULT 1,
                    started_at TIMESTAMPTZ NOT NULL DEFAULT now(), finished_at TIMESTAMPTZ,
                    source_sha256 TEXT, summary JSONB, error_type TEXT,
                    PRIMARY KEY (source_name, run_id)
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS ingested_cases (
                    source_name TEXT NOT NULL, case_id TEXT NOT NULL, folder TEXT NOT NULL,
                    source_sha256 TEXT NOT NULL, fields JSONB NOT NULL, salary_credits JSONB NOT NULL,
                    document_count INTEGER NOT NULL, last_run_id TEXT NOT NULL,
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(), last_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                    PRIMARY KEY (source_name, case_id)
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS ingested_documents (
                    source_name TEXT NOT NULL, case_id TEXT NOT NULL, filename TEXT NOT NULL,
                    sha256 TEXT NOT NULL, doc_type TEXT NOT NULL, pages INTEGER NOT NULL, bytes INTEGER NOT NULL,
                    PRIMARY KEY (source_name, case_id, filename),
                    FOREIGN KEY (source_name, case_id) REFERENCES ingested_cases(source_name, case_id) ON DELETE CASCADE
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS data_quality_reports (
                    source_name TEXT NOT NULL, run_id TEXT NOT NULL, attempt INTEGER NOT NULL,
                    checked_at TIMESTAMPTZ NOT NULL DEFAULT now(), source_sha256 TEXT NOT NULL,
                    report JSONB NOT NULL,
                    PRIMARY KEY (source_name, run_id, attempt),
                    FOREIGN KEY (source_name, run_id) REFERENCES ingestion_runs(source_name, run_id)
                )
            """)

    def save_quality_report(self, source_name: str, run_id: str, fingerprint: str, report: dict) -> None:
        from psycopg.types.json import Jsonb

        with self.connect() as conn:
            conn.execute("""
                INSERT INTO data_quality_reports (source_name, run_id, attempt, source_sha256, report)
                SELECT source_name, run_id, attempts, %s, %s FROM ingestion_runs
                WHERE source_name = %s AND run_id = %s
            """, (fingerprint, Jsonb(report), source_name, run_id))

    def quality_report(self, source_name: str, run_id: str | None = None) -> dict | None:
        from psycopg.rows import dict_row

        with self.connect() as conn, conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute("""
                SELECT q.run_id, q.attempt, q.checked_at, q.source_sha256, q.report, r.status AS ingestion_status
                FROM data_quality_reports q JOIN ingestion_runs r USING (source_name, run_id)
                WHERE q.source_name = %s AND (%s::text IS NULL OR q.run_id = %s)
                ORDER BY q.checked_at DESC LIMIT 1
            """, (source_name, run_id, run_id))
            return cursor.fetchone()

    def begin(self, source_name: str, run_id: str) -> None:
        with self.connect() as conn:
            conn.execute("""
                INSERT INTO ingestion_runs (source_name, run_id, status) VALUES (%s, %s, 'running')
                ON CONFLICT (source_name, run_id) DO UPDATE SET
                    status = 'running', attempts = ingestion_runs.attempts + 1,
                    started_at = now(), finished_at = NULL, summary = NULL, error_type = NULL
            """, (source_name, run_id))

    def fail(self, source_name: str, run_id: str, error_type: str) -> None:
        with self.connect() as conn:
            conn.execute("""
                UPDATE ingestion_runs SET status = 'failed', finished_at = now(), error_type = %s
                WHERE source_name = %s AND run_id = %s
            """, (error_type, source_name, run_id))

    def publish(self, source_name: str, run_id: str, cases: list[dict], fingerprint: str) -> dict:
        from psycopg.types.json import Jsonb

        summary = {"cases": len(cases), "documents": sum(len(c["documents"]) for c in cases),
                   "updated": 0, "unchanged": 0}
        with self.connect() as conn:
            conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", ("ingestion:" + source_name,))
            for case in cases:
                key = (source_name, case["case_id"])
                previous = conn.execute(
                    "SELECT source_sha256 FROM ingested_cases WHERE source_name = %s AND case_id = %s", key,
                ).fetchone()
                if previous and previous[0] == case["source_sha256"]:
                    conn.execute("""
                        UPDATE ingested_cases SET last_seen_at = now(), last_run_id = %s
                        WHERE source_name = %s AND case_id = %s
                    """, (run_id, *key))
                    summary["unchanged"] += 1
                    continue
                conn.execute("""
                    INSERT INTO ingested_cases
                        (source_name, case_id, folder, source_sha256, fields, salary_credits, document_count, last_run_id)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (source_name, case_id) DO UPDATE SET
                        folder = EXCLUDED.folder, source_sha256 = EXCLUDED.source_sha256, fields = EXCLUDED.fields,
                        salary_credits = EXCLUDED.salary_credits, document_count = EXCLUDED.document_count,
                        last_run_id = EXCLUDED.last_run_id, updated_at = now(), last_seen_at = now()
                """, (*key, case["folder"], case["source_sha256"], Jsonb(case["fields"]),
                      Jsonb(case["salary_credits"]), len(case["documents"]), run_id))
                conn.execute("DELETE FROM ingested_documents WHERE source_name = %s AND case_id = %s", key)
                with conn.cursor() as cursor:
                    cursor.executemany("""
                        INSERT INTO ingested_documents (source_name, case_id, filename, sha256, doc_type, pages, bytes)
                        VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """, [(*key, d["filename"], d["sha256"], d["doc_type"], d["pages"], d["bytes"])
                          for d in case["documents"]])
                summary["updated"] += 1
            conn.execute("""
                UPDATE ingestion_runs SET status = 'success', finished_at = now(), source_sha256 = %s, summary = %s
                WHERE source_name = %s AND run_id = %s
            """, (fingerprint, Jsonb(summary), source_name, run_id))
        return summary

    def status(self, source_name: str) -> dict:
        from psycopg.rows import dict_row

        with self.connect() as conn, conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute("""
                SELECT run_id, status, attempts, started_at, finished_at, summary, error_type
                FROM ingestion_runs WHERE source_name = %s ORDER BY started_at DESC LIMIT 1
            """, (source_name,))
            latest = cursor.fetchone()
            cursor.execute("SELECT count(*) AS count FROM ingested_cases WHERE source_name = %s", (source_name,))
            cases = cursor.fetchone()["count"]
            cursor.execute("SELECT count(*) AS count FROM ingested_documents WHERE source_name = %s", (source_name,))
            documents = cursor.fetchone()["count"]
        return {"source_name": source_name, "cases": cases, "documents": documents, "latest_run": latest}


def run_ingestion(source_dir: Path, database_url: str, run_id: str, source_name: str = "sample-loans") -> dict:
    if not IDENTIFIER.fullmatch(source_name) or not run_id or len(run_id) > 250:
        raise ValueError("Invalid source name or run identifier")
    store = IngestionStore(database_url)
    store.initialize()
    store.begin(source_name, run_id)
    try:
        cases, fingerprint = read_source(source_dir)
        report = validate_batch(cases)
        store.save_quality_report(source_name, run_id, fingerprint, report)
        if not report["passed"]:
            raise DataQualityError(f"Quality gate rejected batch: {report['error_count']} failed checks")
        return store.publish(source_name, run_id, cases, fingerprint)
    except DataQualityError:
        store.fail(source_name, run_id, "DataQualityError")
        raise
    except Exception as exc:
        store.fail(source_name, run_id, type(exc).__name__)
        # Avoid putting document contents, filenames or connection strings into Airflow logs.
        raise RuntimeError(f"Ingestion failed ({type(exc).__name__}); previous batch retained") from None
