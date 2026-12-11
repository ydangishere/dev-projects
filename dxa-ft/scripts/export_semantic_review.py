import json
import csv
from pathlib import Path

# Xác định thư mục dự án.
ROOT = Path(__file__).resolve().parents[1]

# File dataset đã vượt qua structural audit.
SOURCE = ROOT / "data/curated/candidate_qa_draft.jsonl"

# File CSV dành cho manual review.
OUTPUT = ROOT / "data/audit/semantic_review_112.csv"

def main():
    # Đọc toàn bộ QA records.
    records = [
        json.loads(line)
        for line in SOURCE.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    rows = []

    # Chuyển mỗi QA record thành một dòng CSV.
    for item in records:
        evidence = item.get("evidence", {})

        rows.append({
            "case_id": item.get("case_id", ""),
            "question": item.get("question", ""),
            "answer": item.get("answer", ""),
            "video_id": item.get("video_id", ""),
            "source_file": item.get("source_file", ""),
            "symptom_evidence": json.dumps(
                evidence.get("symptom", {}),
                ensure_ascii=False
            ),
            "cause_evidence": json.dumps(
                evidence.get("cause", {}),
                ensure_ascii=False
            ),
            "fix_evidence": json.dumps(
                evidence.get("fix", {}),
                ensure_ascii=False
            ),
            "review_status": "pending",
            "review_notes": ""
        })

    # Xuất CSV để review bằng Excel.
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    with OUTPUT.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    print("SEMANTIC REVIEW EXPORT: PASS")
    print("Records:", len(rows))
    print("Output:", OUTPUT)

if __name__ == "__main__":
    main()
