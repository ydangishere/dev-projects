from __future__ import annotations

import json
import os
import uuid
from pathlib import Path

import pytest

from app.ingestion import IngestionStore, SourceError, read_source, run_ingestion


def write_case(root, case_id="CASE-001", amount=120_000_000):
    folder = root / case_id.lower()
    folder.mkdir(exist_ok=True)
    (folder / "loan.txt").write_text(
        f"GIẤY ĐỀ NGHỊ VAY VỐN\nHọ và tên khách hàng: Nguyễn Văn An\nSố CCCD: 079090000001\n"
        f"Số tiền đề nghị vay: {amount}\nThời hạn vay: 36\n", encoding="utf-8",
    )
    return {"case_id": case_id, "folder": folder.name, "applicant": "Nguyễn Văn An"}


def manifest(root, entries):
    (root / "cases.json").write_text(json.dumps(entries, ensure_ascii=False), encoding="utf-8")


def test_source_extracts_only_allowed_values_and_fingerprints_changes(tmp_path):
    entry = write_case(tmp_path)
    manifest(tmp_path, [entry])
    cases, first = read_source(tmp_path)
    assert cases[0]["fields"]["loan_application"] == {"requested_amount": 120_000_000, "term_months": 36}
    serialized = json.dumps(cases, ensure_ascii=False)
    assert "079090000001" not in serialized and "Nguyễn Văn An" not in serialized
    assert read_source(tmp_path)[1] == first
    write_case(tmp_path, amount=150_000_000)
    assert read_source(tmp_path)[1] != first


@pytest.mark.parametrize("entries", [[], {}, [None], [{"case_id": "A", "folder": "../outside"}],
                                     [{"case_id": "../A", "folder": "a"}]])
def test_invalid_manifest_is_rejected(tmp_path, entries):
    manifest(tmp_path, entries)
    with pytest.raises(SourceError):
        read_source(tmp_path)


def test_duplicate_cases_are_rejected(tmp_path):
    entry = write_case(tmp_path)
    manifest(tmp_path, [entry, entry])
    with pytest.raises(SourceError, match="Duplicate"):
        read_source(tmp_path)


@pytest.mark.parametrize("content", [b"", b" " * (10 * 1024 * 1024 + 1)])
def test_empty_or_oversized_document_is_rejected(tmp_path, content):
    entry = write_case(tmp_path)
    manifest(tmp_path, [entry])
    (tmp_path / entry["folder"] / "loan.txt").write_bytes(content)
    with pytest.raises(ValueError):
        read_source(tmp_path)


def test_corrupt_pdf_is_rejected(tmp_path):
    entry = write_case(tmp_path)
    manifest(tmp_path, [entry])
    (tmp_path / entry["folder"] / "bad.pdf").write_bytes(b"not a PDF")
    with pytest.raises(ValueError):
        read_source(tmp_path)


def test_case_without_documents_is_rejected(tmp_path):
    (tmp_path / "empty").mkdir()
    manifest(tmp_path, [{"case_id": "EMPTY", "folder": "empty"}])
    with pytest.raises(SourceError):
        read_source(tmp_path)


@pytest.fixture()
def ingestion_db():
    """Each integration test owns one disposable schema, never the application's tables."""
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TEST_DATABASE_URL to run PostgreSQL ingestion integration tests")
    import psycopg
    from psycopg import sql
    from psycopg.conninfo import make_conninfo

    schema = "test_ingestion_" + uuid.uuid4().hex
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
    test_url = make_conninfo(url, options=f"-c search_path={schema}")
    try:
        yield test_url, IngestionStore(test_url)
    finally:
        with psycopg.connect(url, autocommit=True) as conn:
            conn.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))


def test_real_database_retry_and_changed_file_are_idempotent(tmp_path, ingestion_db):
    url, store = ingestion_db
    manifest(tmp_path, [write_case(tmp_path)])
    first = run_ingestion(tmp_path, url, "run-1")
    assert first == {"cases": 1, "documents": 1, "updated": 1, "unchanged": 0}
    assert run_ingestion(tmp_path, url, "run-1")["unchanged"] == 1
    assert store.status("sample-loans")["latest_run"]["attempts"] == 2
    write_case(tmp_path, amount=150_000_000)
    assert run_ingestion(tmp_path, url, "run-2")["updated"] == 1
    status = store.status("sample-loans")
    assert status["cases"] == status["documents"] == 1
    with store.connect() as conn:
        row = conn.execute("SELECT fields FROM ingested_cases").fetchone()
    assert row[0]["loan_application"]["requested_amount"] == 150_000_000


def test_invalid_source_keeps_previous_batch_and_logs_failure(tmp_path, ingestion_db):
    url, store = ingestion_db
    entry = write_case(tmp_path)
    manifest(tmp_path, [entry])
    run_ingestion(tmp_path, url, "good")
    (tmp_path / entry["folder"] / "bad.pdf").write_bytes(b"invalid")
    with pytest.raises(RuntimeError, match="previous batch retained"):
        run_ingestion(tmp_path, url, "bad")
    status = store.status("sample-loans")
    assert status["cases"] == status["documents"] == 1
    assert status["latest_run"]["status"] == "failed"
    assert status["latest_run"]["error_type"] == "DocumentError"


def test_database_failure_rolls_back_entire_batch(tmp_path, ingestion_db):
    url, store = ingestion_db
    entry = write_case(tmp_path)
    manifest(tmp_path, [entry])
    run_ingestion(tmp_path, url, "good")
    with store.connect() as conn:
        conn.execute("ALTER TABLE ingested_cases ADD CONSTRAINT simulated_failure CHECK (case_id <> 'CASE-002')")
    write_case(tmp_path, amount=150_000_000)
    second = write_case(tmp_path, "CASE-002")
    manifest(tmp_path, [entry, second])
    with pytest.raises(RuntimeError, match="CheckViolation"):
        run_ingestion(tmp_path, url, "bad")
    with store.connect() as conn:
        rows = conn.execute("SELECT fields FROM ingested_cases").fetchall()
    assert len(rows) == 1
    assert rows[0][0]["loan_application"]["requested_amount"] == 120_000_000
    assert store.status("sample-loans")["latest_run"]["status"] == "failed"


def test_removing_document_updates_case_but_omitted_cases_are_retained(tmp_path, ingestion_db):
    url, store = ingestion_db
    first = write_case(tmp_path)
    second = write_case(tmp_path, "CASE-002")
    extra = tmp_path / first["folder"] / "extra.txt"
    extra.write_text("HỢP ĐỒNG LAO ĐỘNG\nMức lương: 25000000", encoding="utf-8")
    manifest(tmp_path, [first, second])
    run_ingestion(tmp_path, url, "first")
    extra.unlink()
    manifest(tmp_path, [first])
    result = run_ingestion(tmp_path, url, "second")
    assert result["updated"] == 1
    status = store.status("sample-loans")
    assert status["cases"] == status["documents"] == 2
    with store.connect() as conn:
        row = conn.execute("SELECT fields FROM ingested_cases WHERE case_id = 'CASE-001'").fetchone()
    assert "labor_contract" not in row[0]


def test_all_demo_cases_can_be_ingested():
    cases, _ = read_source(Path(__file__).resolve().parents[1] / "samples")
    assert len(cases) == 6 and sum(len(case["documents"]) for case in cases) == 24


def test_quality_failure_preserves_data_and_keeps_report_per_attempt(tmp_path, ingestion_db):
    from app.data_quality import DataQualityError

    url, store = ingestion_db
    manifest(tmp_path, [write_case(tmp_path)])
    run_ingestion(tmp_path, url, "good")
    assert store.quality_report("sample-loans", "good")["report"]["passed"]
    write_case(tmp_path, amount=0)
    for _ in range(2):
        with pytest.raises(DataQualityError):
            run_ingestion(tmp_path, url, "bad")
    report = store.quality_report("sample-loans", "bad")
    assert report["attempt"] == 2 and not report["report"]["passed"]
    assert report["ingestion_status"] == "failed"
    with store.connect() as conn:
        assert conn.execute("SELECT count(*) FROM data_quality_reports WHERE run_id = 'bad'").fetchone()[0] == 2
        row = conn.execute("SELECT fields FROM ingested_cases").fetchone()
    assert row[0]["loan_application"]["requested_amount"] == 120_000_000


def test_quality_engine_or_report_store_failure_never_publishes(tmp_path, ingestion_db, monkeypatch):
    from app import ingestion

    url, store = ingestion_db
    manifest(tmp_path, [write_case(tmp_path)])
    run_ingestion(tmp_path, url, "good")
    write_case(tmp_path, amount=150_000_000)

    def unavailable(*args, **kwargs):
        raise RuntimeError("validator unavailable")

    with monkeypatch.context() as patch:
        patch.setattr(ingestion, "validate_batch", unavailable)
        with pytest.raises(RuntimeError, match="previous batch retained"):
            run_ingestion(tmp_path, url, "engine-error")
    with monkeypatch.context() as patch:
        patch.setattr(IngestionStore, "save_quality_report", unavailable)
        with pytest.raises(RuntimeError, match="previous batch retained"):
            run_ingestion(tmp_path, url, "report-error")
    with store.connect() as conn:
        fields = conn.execute("SELECT fields FROM ingested_cases").fetchone()[0]
    assert fields["loan_application"]["requested_amount"] == 120_000_000
