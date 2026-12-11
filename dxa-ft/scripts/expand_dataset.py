import json
import csv
from pathlib import Path
from collections import Counter, defaultdict

ROOT = Path(__file__).resolve().parents[1]
DANA = Path(r"D:\dev-projects\dev-projects\dxa-automative-agent_dana\data")
AUDIT = ROOT / "data" / "audit"
CURATED = ROOT / "data" / "curated"

SOURCES = [
    "knowledge.json",
    "knowledge_batch2.json",
    "knowledge_expert.json",
    "knowledge_youtube_update.json",
]

def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))

def main():
    CURATED.mkdir(parents=True, exist_ok=True)

    # Load all original knowledge cases.
    cases = []
    for filename in SOURCES:
        data = read_json(DANA / filename)
        for case in data.get("cases", []):
            cases.append({**case, "_source": filename})

    # Load evidence matching results.
    evidence_path = AUDIT / "evidence_matching_v2.csv"
    with evidence_path.open(encoding="utf-8-sig", newline="") as f:
        evidence = list(csv.DictReader(f))

    evidence_by_case = defaultdict(list)
    for row in evidence:
        evidence_by_case[row["case_id"]].append(row)

    # Load existing curated records.
    c07_path = CURATED / "C07.json"
    c07 = read_json(c07_path)

    if c07.get("verification_status") != "verified":
        raise ValueError("C07 is not verified. Stopping.")

    # Load explicit owner confirmation for T01/T02.
    confirmation_path = AUDIT / "expert_confirmation.csv"
    with confirmation_path.open(encoding="utf-8-sig", newline="") as f:
        confirmations = list(csv.DictReader(f))

    confirmed_ids = {
        row["CaseID"]
        for row in confirmations
        if row.get("Confirmation") == "owner_confirmed"
        and row.get("ExpertReviewRequired", "").lower() == "false"
    }

    by_id = {case["id"]: case for case in cases}

    # Preserve C07 and create records for owner-confirmed cases.
    curated = [c07]

    for case_id in sorted(confirmed_ids):
        case = by_id.get(case_id)
        if not case:
            raise ValueError(f"Confirmed case missing: {case_id}")

        answer = (
            f"Nguyên nhân: {case.get('cause', '')}\n"
            f"Cách xử lý: {case.get('fix', '')}"
        )

        curated.append({
            "case_id": case_id,
            "video_id": None,
            "question": case.get("symptom", ""),
            "answer": answer,
            "evidence_timestamp": None,
            "verification_status": "owner_confirmed_by_user",
            "source_type": "owner_knowledge_input",
        })

    # Reject empty or duplicate records.
    seen = set()
    for item in curated:
        if item["case_id"] in seen:
            raise ValueError(f"Duplicate curated case: {item['case_id']}")
        seen.add(item["case_id"])

        if not item["question"].strip() or not item["answer"].strip():
            raise ValueError(f"Empty Q/A: {item['case_id']}")

    # Export approved dataset only.
    output = CURATED / "curated_cases.jsonl"
    output.write_text(
        "".join(
            json.dumps(x, ensure_ascii=False) + "\n"
            for x in curated
        ),
        encoding="utf-8"
    )

    # Export review queue for remaining cases.
    review = []

    for case in cases:
        case_id = case["id"]

        if case_id in seen:
            continue

        rows = evidence_by_case.get(case_id, [])

        fields = {}
        for row in rows:
            fields[row["field"]] = (
                f'{row["status"]}; '
                f'score={row["score"]}; '
                f'timestamp={row["evidence_timestamp"]}'
            )

        review.append({
            "case_id": case_id,
            "video_id": case.get("video_id", ""),
            "source": case["_source"],
            "symptom": case.get("symptom", ""),
            "cause": case.get("cause", ""),
            "fix": case.get("fix", ""),
            "evidence_symptom": fields.get("symptom", ""),
            "evidence_cause": fields.get("cause", ""),
            "evidence_fix": fields.get("fix", ""),
            "review_status": "pending_manual_review",
        })

    review_path = AUDIT / "dataset_review_queue.csv"
    with review_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=review[0].keys())
        writer.writeheader()
        writer.writerows(review)

    # Verify final JSONL.
    records = [
        json.loads(line)
        for line in output.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    print("\n===== DXA-FT STAGE 3.2 =====")
    print("Knowledge cases:", len(cases))
    print("Evidence records:", len(evidence))
    print("Curated records:", len(records))
    print("Owner-confirmed:", len(confirmed_ids))
    print("Verified:", sum(
        x["verification_status"] == "verified" for x in records
    ))
    print("Review pending:", len(review))
    print("JSONL validation: PASS")
    print("Output:", output)
    print("Review:", review_path)

if __name__ == "__main__":
    main()
