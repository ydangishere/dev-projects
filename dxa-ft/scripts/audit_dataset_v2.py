import json
from pathlib import Path
from collections import Counter

# Xác định thư mục dự án.
ROOT = Path(__file__).resolve().parents[1]

# Khai báo file dataset đầu vào.
INPUT = ROOT / "data/curated/candidate_qa_draft.jsonl"

# Khai báo báo cáo mới.
REPORT = ROOT / "data/audit/dataset_quality_report_v2.txt"

def main():
    # Đọc toàn bộ QA records.
    records = [
        json.loads(line)
        for line in INPUT.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    errors = []
    warnings = []
    ids = Counter()
    questions = Counter()
    pairs = Counter()

    # Kiểm tra từng record.
    for index, item in enumerate(records, 1):
        case_id = str(item.get("case_id", ""))
        question = str(item.get("question", "")).strip()
        answer = str(item.get("answer", "")).strip()
        source_file = item.get("source_file", "")
        video_id = item.get("video_id")

        # Đếm ID và phát hiện dữ liệu trùng.
        ids[case_id] += 1
        questions[question.lower()] += 1
        pairs[(question.lower(), answer.lower())] += 1

        # Kiểm tra các trường bắt buộc.
        for field in ["case_id", "question", "answer",
                      "source_file", "evidence"]:
            if not item.get(field):
                errors.append(f"{case_id}: missing {field}")

        # Kiểm tra bằng chứng của symptom, cause và fix.
        evidence = item.get("evidence", {})
        statuses = []

        for field in ["symptom", "cause", "fix"]:
            entry = evidence.get(field, {})
            status = entry.get("status", "")
            timestamp = entry.get("timestamp")

            statuses.append(status)

            # Owner-confirmed không bắt buộc có timestamp.
            if status == "owner_confirmed_by_user":
                continue

            # Video evidence phải có timestamp.
            if status and not status.startswith("owner_confirmed"):
                if timestamp is None or timestamp == "":
                    errors.append(
                        f"{case_id}: missing timestamp for {field}"
                    )

            # Thiếu trạng thái xác minh cần review.
            if not status:
                warnings.append(
                    f"{case_id}: missing evidence status for {field}"
                )

        # Cho phép expert case không có Video ID
        # nếu cả ba trường đều được owner xác nhận.
        if not video_id:
            valid_owner_case = (
                source_file == "knowledge_expert.json"
                and all(
                    status == "owner_confirmed_by_user"
                    for status in statuses
                )
            )

            if not valid_owner_case:
                errors.append(
                    f"{case_id}: missing video_id without valid owner confirmation"
                )

        # Không bắt buộc câu hỏi phải có dấu hỏi.
        # Symptom dạng câu mô tả vẫn có thể là user query.

        if not question or not answer:
            errors.append(f"{case_id}: empty question or answer")

    # Kiểm tra trùng lặp.
    duplicate_ids = sum(
        count - 1 for count in ids.values() if count > 1
    )
    duplicate_questions = sum(
        count - 1 for count in questions.values() if count > 1
    )
    duplicate_pairs = sum(
        count - 1 for count in pairs.values() if count > 1
    )

    # Ghi báo cáo kiểm định.
    lines = [
        "===== DXA-FT DATASET AUDIT V2 =====",
        f"Records: {len(records)}",
        f"Unique IDs: {len(ids)}",
        f"Duplicate IDs: {duplicate_ids}",
        f"Duplicate questions: {duplicate_questions}",
        f"Duplicate QA pairs: {duplicate_pairs}",
        f"Errors: {len(errors)}",
        f"Warnings: {len(warnings)}",
        "",
        "ERRORS:",
        *errors,
        "",
        "WARNINGS:",
        *warnings,
    ]

    REPORT.write_text("\n".join(lines), encoding="utf-8")

    # Hiển thị kết quả.
    print("\n".join(lines))
    print("\nReport:", REPORT)

    # Không cho phép chuyển sang training nếu còn lỗi.
    if errors:
        raise SystemExit("AUDIT FAILED")

    print("\nSTRUCTURAL AUDIT V2: PASS")
    print("Manual semantic review is still required.")

if __name__ == "__main__":
    main()
