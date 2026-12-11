import json
import hashlib
from pathlib import Path
from collections import Counter

# Xác định thư mục dự án.
ROOT = Path(__file__).resolve().parents[1]

# Đường dẫn dataset đầu vào.
INPUT = ROOT / "data" / "curated" / "candidate_qa_draft.jsonl"

# Đường dẫn báo cáo audit.
REPORT = ROOT / "data" / "audit" / "dataset_quality_report.txt"

def main():
    # Kiểm tra file dataset có tồn tại.
    if not INPUT.is_file():
        raise FileNotFoundError(INPUT)

    # Đọc từng QA record từ JSONL.
    records = [
        json.loads(line)
        for line in INPUT.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    # Khởi tạo bộ đếm và danh sách lỗi.
    errors = []
    warnings = []
    seen_ids = Counter()
    seen_questions = Counter()
    seen_pairs = Counter()

    # Kiểm tra từng record.
    for index, item in enumerate(records, start=1):
        case_id = str(item.get("case_id", ""))
        question = str(item.get("question", "")).strip()
        answer = str(item.get("answer", "")).strip()

        # Đếm ID để phát hiện trùng lặp.
        seen_ids[case_id] += 1

        # Chuẩn hóa câu hỏi để phát hiện câu trùng.
        normalized_question = " ".join(question.lower().split())
        seen_questions[normalized_question] += 1

        # Tạo fingerprint từ câu hỏi và câu trả lời.
        fingerprint = hashlib.sha256(
            (normalized_question + "|" + answer.lower()).encode("utf-8")
        ).hexdigest()
        seen_pairs[fingerprint] += 1

        # Kiểm tra các trường bắt buộc.
        required = [
            "case_id", "question", "answer",
            "video_id", "source_file", "evidence"
        ]

        for field in required:
            if item.get(field) is None or item.get(field) == "":
                errors.append(
                    f"Record {index}: missing {field}"
                )

        # Kiểm tra câu hỏi và câu trả lời.
        if not question or not answer:
            errors.append(f"Record {index}: empty QA")

        # Cảnh báo nếu câu hỏi chỉ là triệu chứng.
        if question and not any(
            word in question.lower()
            for word in ["?", "tại sao", "vì sao", "làm sao", "như thế nào"]
        ):
            warnings.append(
                f"{case_id}: question may need natural-language rewriting"
            )

        # Kiểm tra bằng chứng của ba trường.
        evidence = item.get("evidence", {})

        for field in ["symptom", "cause", "fix"]:
            source = evidence.get(field, {})
            if not source.get("status") or not source.get("timestamp"):
                warnings.append(
                    f"{case_id}: incomplete evidence for {field}"
                )

    # Phát hiện ID và câu hỏi trùng.
    duplicate_ids = [
        key for key, count in seen_ids.items()
        if count > 1
    ]

    duplicate_questions = [
        key for key, count in seen_questions.items()
        if key and count > 1
    ]

    duplicate_pairs = sum(
        count - 1 for count in seen_pairs.values() if count > 1
    )

    # Tổng hợp báo cáo.
    lines = [
        "===== DXA-FT DATASET QUALITY AUDIT =====",
        f"Total records: {len(records)}",
        f"Unique case IDs: {len(seen_ids)}",
        f"Duplicate case IDs: {len(duplicate_ids)}",
        f"Duplicate questions: {len(duplicate_questions)}",
        f"Duplicate QA pairs: {duplicate_pairs}",
        f"Errors: {len(errors)}",
        f"Warnings: {len(warnings)}",
        "",
        "===== ERRORS =====",
        *errors,
        "",
        "===== WARNINGS =====",
        *warnings,
        "",
        "===== SAMPLE QA =====",
    ]

    # Hiển thị 5 QA pairs đầu tiên để kiểm tra thủ công.
    for item in records[:5]:
        lines.extend([
            "",
            f"Case: {item['case_id']}",
            f"Question: {item['question']}",
            f"Answer: {item['answer']}",
            f"Video ID: {item.get('video_id')}",
        ])

    # Lưu báo cáo audit.
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(lines), encoding="utf-8")

    # In kết quả kiểm tra.
    print("\n".join(lines))
    print("\nReport saved:", REPORT)

    # Không tự động xác nhận dataset đạt chuẩn nếu còn lỗi.
    if errors:
        raise SystemExit("AUDIT FAILED: Fix errors before training")

    print("\nSTRUCTURAL AUDIT: PASS")
    print("Manual quality review is still required.")

if __name__ == "__main__":
    main()
