import csv
import json
from pathlib import Path
from collections import defaultdict, Counter

# Khai báo thư mục dự án.
ROOT = Path(__file__).resolve().parents[1]
DANA = Path(
    r"D:\dev-projects\dev-projects\dxa-automative-agent_dana\data"
)

AUDIT = ROOT / "data" / "audit"
CURATED = ROOT / "data" / "curated"

# Bốn nguồn Knowledge Base.
SOURCES = [
    "knowledge.json",
    "knowledge_batch2.json",
    "knowledge_expert.json",
    "knowledge_youtube_update.json",
]

# Ba trường cần có bằng chứng cho mỗi QA pair.
FIELDS = ["symptom", "cause", "fix"]

# Chỉ chấp nhận các trạng thái bằng chứng đủ mạnh.
ACCEPTED = {
    "candidate_within_120s",
    "owner_confirmed_by_user",
}

def load_json(path):
    # Đọc JSON với hỗ trợ UTF-8 BOM.
    return json.loads(path.read_text(encoding="utf-8-sig"))

def main():
    CURATED.mkdir(parents=True, exist_ok=True)

    # Đọc toàn bộ 125 cases từ bốn nguồn.
    cases = []

    for filename in SOURCES:
        data = load_json(DANA / filename)

        for case in data.get("cases", []):
            cases.append({
                **case,
                "_source": filename
            })

    # Đọc kết quả đối chiếu transcript.
    evidence_file = AUDIT / "evidence_matching_v2.csv"

    with evidence_file.open(
        encoding="utf-8-sig", newline=""
    ) as file:
        evidence_rows = list(csv.DictReader(file))

    # Gom trạng thái bằng chứng theo Case ID và field.
    evidence_index = defaultdict(dict)

    for row in evidence_rows:
        evidence_index[row["case_id"]][row["field"]] = row

    candidates = []
    review_queue = []

    # Xử lý từng Knowledge Case.
    for case in cases:
        case_id = str(case.get("id", ""))

        # Lấy nội dung câu hỏi và câu trả lời.
        question = str(case.get("symptom") or "").strip()
        cause = str(case.get("cause") or "").strip()
        fix = str(case.get("fix") or "").strip()

        # Không tạo QA pair nếu thiếu nội dung.
        if not question or not cause or not fix:
            review_queue.append({
                "case_id": case_id,
                "reason": "missing_question_cause_or_fix",
                "source": case["_source"]
            })
            continue

        # Kiểm tra trạng thái evidence của cả ba trường.
        field_evidence = evidence_index.get(case_id, {})

        statuses = {
            field: field_evidence.get(field, {}).get("status", "")
            for field in FIELDS
        }

        # Chỉ giữ case khi cả ba trường đạt tiêu chuẩn.
        if not all(status in ACCEPTED for status in statuses.values()):
            review_queue.append({
                "case_id": case_id,
                "reason": "evidence_requires_review",
                "source": case["_source"],
                "symptom_status": statuses["symptom"],
                "cause_status": statuses["cause"],
                "fix_status": statuses["fix"]
            })
            continue

        # Lưu câu trả lời cùng nguồn bằng chứng.
        answer = f"Nguyên nhân: {cause}\nCách xử lý: {fix}"

        evidence = {
            field: {
                "status": field_evidence[field]["status"],
                "timestamp": field_evidence[field].get(
                    "evidence_timestamp", ""
                ),
                "video_id": case.get("video_id")
            }
            for field in FIELDS
        }

        candidates.append({
            "case_id": case_id,
            "question": question,
            "answer": answer,
            "video_id": case.get("video_id"),
            "source_timestamp": case.get("t"),
            "source_file": case["_source"],
            "evidence": evidence,
            "verification_status": "evidence_candidate"
        })

    # Ghi dataset ứng viên, chưa phải training dataset.
    candidate_file = CURATED / "candidate_qa_draft.jsonl"

    with candidate_file.open("w", encoding="utf-8") as file:
        for item in candidates:
            file.write(json.dumps(item, ensure_ascii=False) + "\n")

    # Xuất hàng đợi các case cần review thủ công.
    review_file = AUDIT / "dataset_review_queue.csv"

    if review_queue:
        with review_file.open(
            "w", encoding="utf-8-sig", newline=""
        ) as file:
            writer = csv.DictWriter(
                file,
                fieldnames=review_queue[0].keys()
            )
            writer.writeheader()
            writer.writerows(review_queue)

    # Đếm trạng thái để kiểm tra kết quả.
    print("\n===== DXA-FT QA DATASET SUMMARY =====")
    print("Knowledge cases:", len(cases))
    print("QA candidates:", len(candidates))
    print("Cases requiring review:", len(review_queue))
    print("Candidate dataset:", candidate_file)
    print("Review queue:", review_file)
    print("\nSTATUS: DATASET DRAFT GENERATED")
    print("Training is NOT started.")

if __name__ == "__main__":
    main()
