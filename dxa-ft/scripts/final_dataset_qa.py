"""Package a manual, source-text QA review without releasing a training dataset.

This script checks review integrity, not technical truth. Semantic decisions are
explicit inputs made after reading the embedded transcripts. It never loads a
model, accesses original external source paths, or reads held-out answers.
"""

import argparse
import copy
import csv
import hashlib
import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def local_path(value):
    path = (ROOT / value).resolve()
    if not path.is_relative_to(ROOT):
        raise ValueError(f"Outside workspace: {value}")
    return path


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def sha256(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def write_json(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--decisions", required=True)
    args = parser.parse_args()
    out = local_path(args.output)
    decisions_path = local_path(args.decisions)
    before = read_json(out / "preservation_before.json")
    base = ROOT / "data/audit/stage_7_9_4_2"
    candidates_path = base / "cleaning_review_v3_round3.json"
    candidates = read_json(candidates_path)
    original = read_json(base / "cleaning_review.json")
    decisions = read_json(decisions_path)
    train_path = ROOT / "data/splits/stage_7_4_2/train.jsonl"
    train = [json.loads(line) for line in train_path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]
    train_by_id = {row["case_id"]: row for row in train}
    originals = {row["case_id"]: row for row in original}
    errors = []

    def check(condition, message):
        if not condition:
            errors.append(message)

    ids = [row["case_id"] for row in candidates]
    check(len(ids) == 40 and len(set(ids)) == 40, "Expected 40 unique candidates")
    check(set(ids) == set(originals) == set(decisions), "Review/candidate/source ID mismatch")
    check(len(train) == len(train_by_id) == 100, "Expected 100 unique training records")
    with (ROOT / "data/audit/expert_confirmation.csv").open(encoding="utf-8-sig", newline="") as stream:
        confirmed = {row["CaseID"] for row in csv.DictReader(stream) if row["Confirmation"] == "owner_confirmed"}
    check(confirmed == {"T01", "T02"}, "Unexpected owner confirmations")

    results, revised = [], []
    valid_statuses = {"OWNER_CONFIRMED_PRESERVED", "SOURCE_SUPPORTED_AI_REVIEW",
                      "CORRECTED_SOURCE_SUPPORTED_AI_REVIEW", "OWNER_REVIEW_REQUIRED"}
    for row in candidates:
        cid = row["case_id"]
        old = originals.get(cid, {})
        decision = decisions.get(cid, {})
        status = decision.get("status")
        check(status in valid_statuses, f"{cid}: missing/invalid decision")
        for field in ("question", "original_answer", "video_id", "source_files", "source_evidence"):
            check(row.get(field) == old.get(field), f"{cid}: source provenance changed: {field}")
        training_row = train_by_id.get(cid, {})
        check(training_row.get("question") == row["question"], f"{cid}: original question differs from training")
        check(training_row.get("answer") == row["original_answer"], f"{cid}: original answer differs from training")
        source = "\n".join(row["source_evidence"])
        lines = {}
        for line in source.splitlines():
            match = re.match(r"^\[(\d+)\]", line)
            if match:
                lines.setdefault(int(match.group(1)), []).append(line)
        evidence = []
        for group in decision.get("evidence_groups", []):
            quotes = []
            for timestamp in group["timestamps"]:
                check(timestamp in lines, f"{cid}: missing timestamp {timestamp}")
                quotes.extend(lines.get(timestamp, []))
            evidence.append({"claim_or_issue": group["claim_or_issue"], "timestamps": group["timestamps"], "exact_source_quotes": quotes})
        updated = copy.deepcopy(row)
        edits = {}
        for field in ("revised_question", "revised_answer"):
            if field in decision:
                check(cid not in confirmed, f"{cid}: owner-confirmed content cannot be edited")
                check(status == "CORRECTED_SOURCE_SUPPORTED_AI_REVIEW", f"{cid}: unexpected content edit status")
                edits[field] = {"before": row[field], "after": decision[field]}
                updated[field] = decision[field]
        if cid in confirmed:
            check(status == "OWNER_CONFIRMED_PRESERVED", f"{cid}: confirmation lost")
            check(row["revised_question"] == old["question"] and row["revised_answer"] == old["original_answer"], f"{cid}: owner content changed")
            check(updated == row, f"{cid}: owner record changed")
        else:
            check(bool(evidence), f"{cid}: no source-text review evidence")
            # Old model assertions stay in the immutable input, not the new QA copy.
            for field in ("model_review", "evidence_quote_valid", "selected_evidence"):
                updated.pop(field, None)
            updated["review_status"] = status
            updated["qa_evidence"] = evidence
        if status == "OWNER_REVIEW_REQUIRED":
            check(bool(decision.get("owner_action")), f"{cid}: missing owner action")
        check(bool(decision.get("finding")), f"{cid}: missing semantic assessment")
        prior_quotes = row.get("selected_evidence", []) or [row.get("model_review", {}).get("evidence_quote", "")]
        prior_quotes = [q for q in prior_quotes if q]
        results.append({
            "case_id": cid, "video_id": row["video_id"], "status": status,
            "finding": decision.get("finding"), "original_question": row["question"],
            "candidate_question": row["revised_question"], "candidate_answer": row["revised_answer"],
            "reviewed_question": updated["revised_question"], "reviewed_answer": updated["revised_answer"],
            "content_edits": edits, "evidence_groups": evidence,
            "prior_quote_text_present": all(q in source for q in prior_quotes) if prior_quotes else None,
            "prior_citation_assessment": decision.get("prior_citation_assessment", "OWNER_CONFIRMED_NO_TRANSCRIPT"),
            "owner_action": decision.get("owner_action"),
            "source_text_sha256": hashlib.sha256(source.encode("utf-8")).hexdigest(),
            "evidence_scope": "owner confirmation" if cid in confirmed else "repository-embedded transcript text",
            "independent_expert_verification": False,
        })
        revised.append(updated)

    preservation = {}
    for name, baseline in before["files"].items():
        path = local_path(name)
        actual = sha256(path) if path.is_file() else None
        preservation[name] = {"before_sha256": baseline["sha256"], "after_sha256": actual, "unchanged": actual == baseline["sha256"]}
        check(actual == baseline["sha256"], f"Protected file changed: {name}")

    unresolved = [row for row in results if row["status"] == "OWNER_REVIEW_REQUIRED"]
    counts = dict(Counter(row["status"] for row in results))
    ended = datetime.now(timezone.utc)
    duration = (ended - datetime.fromisoformat(before["started_at_utc"])).total_seconds()
    execution = "FAIL" if errors else "PASS"
    quality = "FAIL - OWNER REVIEW REQUIRED" if unresolved else ("NOT VERIFIED" if errors else "SOURCE-TEXT QA ONLY")
    summary = {
        "project": "DXA-FT", "stage": "7.9.4.2 / Final Dataset QA", "task": "Final Dataset QA and recoverable source-text corrections",
        "execution_status": execution, "quality_status": quality, "processed": len(results), "counts": counts,
        "unresolved_case_ids": [row["case_id"] for row in unresolved], "execution_errors": errors,
        "corrected_content_records": sum(bool(row["content_edits"]) for row in results),
        "protected_files_checked": len(preservation), "all_protected_files_unchanged": all(p["unchanged"] for p in preservation.values()),
        "started_at_utc": before["started_at_utc"], "ended_at_utc": ended.isoformat(), "duration_seconds": round(duration, 2),
        "duration_scope": "From preservation snapshot; earlier discovery/inspection excluded",
        "input_sha256": sha256(candidates_path), "decisions_sha256": sha256(decisions_path), "script_sha256": sha256(Path(__file__)),
        "source_scope": "Embedded transcripts compared with answers, not evidence IDs alone. External DXA DANA paths were not accessed. Original audio/video was not reviewed.",
        "limitations": ["AI source-text QA is not independent expert verification.", "Copied transcript text can contain transcription errors.", "Dataset V3 duplicate/leakage/chat/512-token gates have not been executed because Final Dataset QA failed."],
        "release_authorized": False, "dataset_v3_built": False, "training_started": False,
        "validation_used": False, "held_out_test_used": False, "held_out_test_handling": "opaque byte hashes only",
        "paid_api_used": False, "stage_8_started": False,
        "next_action": "STOP. Owner/expert resolves the nine documented cases; then rerun Final Dataset QA before Dataset V3 build.",
    }
    write_json(out / "qa_results.json", {"summary": summary, "records": results})
    write_json(out / "unresolved_cases.json", unresolved)
    write_json(out / "reviewed_candidates_NOT_RELEASED.json", {"release_authorized": False, "quality_status": quality, "records": revised})
    write_json(out / "preservation_after.json", preservation)
    packet = ["# DXA-FT owner review required", "", f"Reviewed: {len(results)}/40. Unresolved: {len(unresolved)}. No dataset release or training is authorized by this packet.", "", "AI review used the repository's embedded transcript text, not original video/audio or independent expert verification.", "", "Resolve each entry with a precise corrected question/answer and supporting source segment or explicit owner confirmation. Preserve T01 and T02. Do not approve by evidence ID alone."]
    for row in unresolved:
        packet += ["", f"## {row['case_id']} — {row['original_question']}", "", f"Finding: {row['finding']}", "", f"Owner action: {row['owner_action']}", "", "Current unapproved candidate:", "", row["candidate_answer"], "", f"Video reference: {row['video_id']} (not opened)"]
        for group in row["evidence_groups"]:
            packet += ["", group["claim_or_issue"], ""] + ["> " + quote for quote in group["exact_source_quotes"]]
    (out / "owner_review_packet.md").open("x", encoding="utf-8").write("\n".join(packet) + "\n")
    report = "\n".join([
        "========== FINAL EXECUTION REPORT ==========", "Project: DXA-FT", f"Stage: {summary['stage']}", f"Task: {summary['task']}",
        f"Execution status: {execution}", f"Quality status: {quality}", f"Processed: {len(results)}/40 candidates; {counts}",
        f"Errors: {len(errors)} execution/integrity errors; {len(unresolved)} unresolved quality cases",
        "Failure reason: Ambiguous or unsupported technical evidence requires owner review; see owner_review_packet.md.",
        f"Duration: {duration:.2f} seconds since preservation snapshot (earlier discovery excluded)",
        f"Output: {out.relative_to(ROOT).as_posix()}", f"Next action: {summary['next_action']}",
        f"Preservation: {len(preservation)} protected files checked; unchanged={summary['all_protected_files_unchanged']}",
        f"Recoverable corrections: {summary['corrected_content_records']} records in audit copy only",
        "Limits: AI source-text QA only; no independent expert verification; no V3 build/training/validation/test evaluation; Stage 8 not started.",
        "============================================", "",
    ])
    (out / "final_execution_report.txt").open("x", encoding="utf-8").write(report)
    print(report)
    if errors:
        for error in errors:
            print("ERROR:", error)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
