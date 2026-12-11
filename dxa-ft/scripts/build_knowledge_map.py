import csv
import re
from pathlib import Path
from collections import Counter, defaultdict

# Xác định thư mục gốc DXA-FT.
ROOT = Path(__file__).resolve().parents[1]

# File dataset release gồm 112 QA cases.
INPUT = ROOT / "data/curated/semantic_review_release.csv"

# File kết quả phân loại từng QA case.
OUTPUT = ROOT / "data/audit/knowledge_map_112_v1.csv"

# File tổng hợp số lượng theo chủ đề.
REPORT = ROOT / "data/audit/knowledge_map_report_v1.txt"

# Khai báo các nhóm kiến thức kỹ thuật.
# Từ khóa được dùng để gợi ý phân loại, không tự xác nhận tính đúng chuyên môn.
TAXONOMY = {
    "carburetor_fuel": [
        "bình xăng con", "chế hòa khí", "xăng gió",
        "béc phụ", "béc", "giclơ", "giclo",
        "phao xăng", "ralenti", "garanti",
        "ga lăng ti", "vít gió", "vít xăng",
        "chén xăng", "hao xăng", "dư xăng",
        "canh xăng", "lọc xăng", "kim xăng",
    ],
    "ignition_spark_plug": [
        "bugi", "bu gi", "mobin", "mô bin",
        "ic đánh lửa", "đánh lửa", "tia lửa",
        "điện lửa", "chụp bugi", "khe hở bugi",
    ],
    "engine_cylinder_crankcase": [
        "piston", "pít tông", "xéc măng", "xec mang",
        "lòng", "đóng lòng", "dên", "trục khuỷu",
        "lốc máy", "lốc giữa", "lốc số",
        "xi lanh", "xy lanh", "nòng",
        "khoét lốc", "tiện lốc", "máy 54",
        "máy 96", "máy 100", "đôn dên",
    ],
    "clutch_transmission": [
        "bộ nồi", "nồi xe", "nồi", "bố nồi",
        "lá bố", "chuông nồi", "ly hợp",
        "côn xe", "hộp số", "nhông", "dĩa",
        "nhông dĩa", "sang số", "cần số",
    ],
    "brake_wheel_chassis": [
        "thắng", "phanh", "heo dầu", "heo thắng",
        "má thắng", "má phanh", "dây dầu",
        "dây thắng", "dây áp lực cao",
        "piston thắng", "bánh xe", "lốp",
        "vỏ xe", "niềng", "bạc đạn bánh",
    ],
    "intake_exhaust": [
        "co gió", "cổ hút", "lọc gió",
        "ống hút", "cổ pô", "ống pô",
        "ống xả", "khí thải", "pô xe",
    ],
    "lubrication_cooling": [
        "bơm nhớt", "nhớt", "dầu nhớt",
        "thiếu nhớt", "rò nhớt",
        "nước làm mát", "két nước",
        "tản nhiệt", "quá nhiệt", "nóng máy",
    ],
    "electrical_starter": [
        "ắc quy", "bình điện", "máy phát",
        "cuộn lửa", "dây điện", "cầu chì",
        "relay", "rơ le", "củ đề",
        "nhông đề", "máy đề", "sạc điện",
        "đèn xe", "hệ thống điện",
    ],
    "maintenance_assembly": [
        "vệ sinh", "rỉ sét", "gỉ sét",
        "bảo dưỡng", "tháo lắp",
        "lắp ráp", "thay thế", "sơn lại",
    ],
}


def normalize(text):
    # Chuẩn hóa chữ thường và khoảng trắng.
    return re.sub(r"\s+", " ", str(text).lower()).strip()


def classify_record(item):
    # Kết hợp câu hỏi và câu trả lời để tìm chủ đề.
    text = normalize(
        item.get("question", "") + " " +
        item.get("answer", "")
    )

    # Đếm số từ khóa khớp trong từng nhóm.
    scores = {}
    matched_terms = {}

    for category, keywords in TAXONOMY.items():

        # Tìm các từ khóa xuất hiện trong nội dung.
        matches = [
            keyword for keyword in keywords
            if normalize(keyword) in text
        ]

        if matches:
            scores[category] = len(matches)
            matched_terms[category] = matches

    # Không tự đoán nếu không tìm thấy từ khóa.
    if not scores:
        return {
            "primary_category": "needs_manual_classification",
            "all_categories": "",
            "matched_keywords": "",
            "classification_status": "needs_review",
        }

    # Chọn nhóm có nhiều từ khóa khớp nhất.
    # Các nhóm phụ vẫn được giữ lại.
    ordered = sorted(
        scores,
        key=lambda category: (-scores[category], category)
    )

    primary = ordered[0]

    # Ghi toàn bộ nhóm kiến thức được phát hiện.
    all_categories = ";".join(ordered)

    # Ghi các từ khóa để người review kiểm tra.
    all_keywords = ";".join(
        f"{category}:[{','.join(matched_terms[category])}]"
        for category in ordered
    )

    # Gắn cờ để phân biệt kết quả tự động.
    return {
        "primary_category": primary,
        "all_categories": all_categories,
        "matched_keywords": all_keywords,
        "classification_status": "auto_suggested",
    }


def main():

    # Đọc dataset release.
    with INPUT.open(
        encoding="utf-8-sig",
        newline=""
    ) as file:
        records = list(csv.DictReader(file))

    # Kiểm tra đúng 112 QA cases.
    if len(records) != 112:
        raise ValueError(
            f"Expected 112 cases, found {len(records)}"
        )

    # Kiểm tra các trường đầu vào.
    required = ["case_id", "question", "answer"]

    for item in records:
        for field in required:
            if not item.get(field, "").strip():
                raise ValueError(
                    f"{item.get('case_id')}: missing {field}"
                )

    # Kiểm tra ID trùng lặp.
    ids = [item["case_id"] for item in records]

    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate case IDs detected.")

    # Tạo kết quả phân loại.
    results = []

    for item in records:

        # Phân loại theo nội dung câu hỏi và câu trả lời.
        classification = classify_record(item)

        # Giữ nguyên dữ liệu gốc, chỉ thêm trường phân loại.
        results.append({
            **item,
            **classification,
        })

    # Xuất CSV kết quả.
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    with OUTPUT.open(
        "w",
        encoding="utf-8-sig",
        newline=""
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=list(results[0].keys())
        )

        writer.writeheader()
        writer.writerows(results)

    # Đếm số case theo nhóm chính.
    primary_counts = Counter(
        item["primary_category"]
        for item in results
    )

    # Đếm số case theo tất cả nhóm được phát hiện.
    multi_counts = Counter()

    for item in results:
        categories = item["all_categories"].split(";")

        for category in categories:
            if category:
                multi_counts[category] += 1

    # Đếm số video khác nhau trong từng nhóm chính.
    video_groups = defaultdict(set)

    for item in results:

        category = item["primary_category"]
        video_id = item.get("video_id", "").strip()

        if video_id:
            video_groups[category].add(video_id)

    # Tách những case chưa phân loại được.
    unclassified = [
        item for item in results
        if item["classification_status"] == "needs_review"
    ]

    # Tạo báo cáo tổng hợp.
    lines = [
        "===== DXA-FT KNOWLEDGE MAP =====",
        f"Total QA cases: {len(results)}",
        f"Unique Video IDs: {len(set(x.get('video_id', '') for x in results if x.get('video_id', '').strip()))}",
        f"Primary categories: {len(primary_counts) - (1 if 'needs_manual_classification' in primary_counts else 0)}",
        f"Unclassified cases: {len(unclassified)}",
        "",
        "===== PRIMARY CATEGORY DISTRIBUTION =====",
    ]

    for category, count in primary_counts.most_common():

        videos = len(video_groups[category])

        lines.append(
            f"{category}: {count} cases | {videos} videos"
        )

    lines.extend([
        "",
        "===== MULTI-LABEL CATEGORY DISTRIBUTION =====",
    ])

    for category, count in multi_counts.most_common():
        lines.append(f"{category}: {count} cases")

    lines.extend([
        "",
        "===== CASES NEEDING MANUAL CLASSIFICATION =====",
    ])

    if unclassified:
        for item in unclassified:
            lines.append(
                f"{item['case_id']} | "
                f"{item.get('video_id', '')} | "
                f"{item.get('question', '')}"
            )
    else:
        lines.append("None")

    lines.extend([
        "",
        "NOTE:",
        "Categories are automatic keyword suggestions.",
        "Multi-label counts may exceed 112.",
        "Manual semantic verification is not performed.",
        "No original QA records were modified.",
    ])

    # Lưu báo cáo TXT.
    REPORT.write_text(
        "\n".join(lines),
        encoding="utf-8"
    )

    # Hiển thị kết quả.
    print("\n".join(lines))
    print("\nKNOWLEDGE MAP: PASS")
    print("CSV:", OUTPUT)
    print("Report:", REPORT)


if __name__ == "__main__":
    main()
