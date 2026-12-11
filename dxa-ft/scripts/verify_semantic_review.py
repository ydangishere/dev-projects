import csv
from pathlib import Path
from collections import Counter

# Khai báo file đầu vào và đầu ra.
ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data/audit/semantic_review_112.csv"
RESULT = ROOT / "data/audit/semantic_review_ollama.csv"
REPORT = ROOT / "data/audit/semantic_review_integrity.txt"

# Đọc CSV bằng UTF-8.
def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def main():
    source = read_csv(SOURCE)
    result = read_csv(RESULT)

    # So sánh danh sách Case ID.
    source_ids = [x["case_id"] for x in source]
    result_ids = [x["case_id"] for x in result]

    missing = sorted(set(source_ids) - set(result_ids))
    extra = sorted(set(result_ids) - set(source_ids))

    # Phát hiện ID trùng.
    duplicates = [
        case_id for case_id, count in Counter(result_ids).items()
        if count > 1
    ]

    # Thống kê trạng thái AI.
    counts = Counter(
        x.get("ai_assessment", "")
        for x in result
    )

    # Kiểm tra các trường kết quả.
    missing_assessment = [
        x["case_id"] for x in result
        if not x.get("ai_assessment")
    ]

    # Kiểm tra trích dẫn bằng chứng trống.
    empty_quotes = [
        x["case_id"] for x in result
        if x.get("ai_assessment") in {
            "supported", "partial", "contradicted"
        }
        and not x.get("ai_evidence_quote", "").strip()
    ]

    # Kiểm tra confidence bất thường.
    invalid_confidence = []

    for x in result:
        value = x.get("ai_confidence", "").strip()

        if value:
            try:
                score = float(value)
                if not 0 <= score <= 100:
                    invalid_confidence.append(x["case_id"])
            except ValueError:
                invalid_confidence.append(x["case_id"])

    # Tổng hợp kết quả.
    lines = [
        "===== DXA-FT SEMANTIC REVIEW INTEGRITY =====",
        f"Source records: {len(source)}",
        f"Result records: {len(result)}",
        f"Unique result IDs: {len(set(result_ids))}",
        f"Missing IDs: {len(missing)}",
        f"Extra IDs: {len(extra)}",
        f"Duplicate IDs: {len(duplicates)}",
        f"Missing assessments: {len(missing_assessment)}",
        f"Empty evidence quotes: {len(empty_quotes)}",
        f"Invalid confidence: {len(invalid_confidence)}",
        "",
        "ASSESSMENT COUNTS:"
    ]

    for status, count in sorted(counts.items()):
        lines.append(f"{status}: {count}")

    lines.extend([
        "",
        f"Missing cases: {missing}",
        f"Extra cases: {extra}",
        f"Duplicate cases: {duplicates}",
        f"Empty evidence quote cases: {empty_quotes}",
        "",
        "NOTE: Structural integrity does not prove semantic correctness."
    ])

    # Kiểm tra điều kiện toàn vẹn cơ bản.
    passed = (
        len(source) == len(result)
        and not missing
        and not extra
        and not duplicates
        and not missing_assessment
    )

    lines.append(
        "\nINTEGRITY AUDIT: " + ("PASS" if passed else "FAIL")
    )

    # Lưu báo cáo.
    REPORT.write_text("\n".join(lines), encoding="utf-8")

    # Hiển thị báo cáo.
    print("\n".join(lines))
    print("\nReport:", REPORT)

    if not passed:
        raise SystemExit(1)

if __name__ == "__main__":
    main()
