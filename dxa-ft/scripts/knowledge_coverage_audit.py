import csv
import re
import unicodedata
from pathlib import Path
from collections import defaultdict
from itertools import combinations

# Xác định thư mục dự án.
ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / "data/audit"

# Khai báo các file đầu vào và đầu ra.
INPUT = AUDIT / "knowledge_map_112_v2.csv"
OUTPUT = AUDIT / "knowledge_coverage_report.csv"
SIMILARITY = AUDIT / "knowledge_similarity_pairs.csv"
REPORT = AUDIT / "knowledge_coverage_report.txt"

# Đọc dataset.
with INPUT.open(encoding="utf-8-sig", newline="") as f:
    records = list(csv.DictReader(f))

# Kiểm tra số lượng và ID.
assert len(records) == 112, "Expected 112 cases"
assert len({r["case_id"] for r in records}) == 112

# Nhóm các ca theo chủ đề kỹ thuật.
groups = defaultdict(list)

for r in records:
    category = r["primary_category"].strip()

    if not category or category == "needs_manual_classification":
        raise ValueError("Unclassified case: " + r["case_id"])

    groups[category].append(r)

# Kiểm tra số nhóm kiến thức.
assert len(groups) == 12, "Expected 12 categories"

# Xác định nhóm nguồn độc lập.
def source_group(r):
    video = (r.get("video_id") or "").strip()

    # Các ca chuyên gia không có video được giữ chung.
    return video if video else "EXPERT_SOURCE"

# Chuẩn hóa văn bản để so sánh.
def tokens(text):
    text = unicodedata.normalize("NFC", text.lower())
    return set(re.findall(r"\w+", text))

# Tính độ tương đồng Jaccard.
def similarity(a, b):
    x, y = tokens(a), tokens(b)
    return len(x & y) / len(x | y) if x | y else 0.0

# Chuẩn bị báo cáo.
summary = []
pairs = []

# So sánh tất cả cặp ca, kể cả khác chủ đề.
for a, b in combinations(records, 2):

    # So sánh câu hỏi.
    qs = similarity(a["question"], b["question"])

    # So sánh câu trả lời.
    ans = similarity(a["answer"], b["answer"])

    # Ghi nhận các cặp có độ tương đồng cao.
    if qs >= 0.65 or ans >= 0.65:
        pairs.append({
            "case_a": a["case_id"],
            "case_b": b["case_id"],
            "category_a": a["primary_category"],
            "category_b": b["primary_category"],
            "source_a": source_group(a),
            "source_b": source_group(b),
            "same_source": source_group(a) == source_group(b),
            "question_similarity": round(qs, 4),
            "answer_similarity": round(ans, 4),
        })

# Kiểm tra độ bao phủ từng nhóm.
for category, items in groups.items():

    # Đếm số ca và nguồn độc lập.
    count = len(items)
    sources = {source_group(r) for r in items}
    source_count = len(sources)

    # Đề xuất chiến lược chia dataset.
    if count <= 3 or source_count < 3:
        strategy = "TRAIN_PRIORITY"

    elif count >= 10 and source_count >= 3:
        strategy = "TRAIN_VAL_TEST_CANDIDATE"

    else:
        strategy = "TRAIN_PLUS_OPTIONAL_HOLDOUT"

    # Ghi kết quả từng nhóm.
    summary.append({
        "category": category,
        "case_count": count,
        "independent_source_groups": source_count,
        "recommended_strategy": strategy,
        "case_ids": ";".join(r["case_id"] for r in items),
        "source_ids": ";".join(sorted(sources)),
    })

# Sắp xếp nhóm theo số lượng ca.
summary.sort(key=lambda x: -x["case_count"])

# Xuất báo cáo CSV.
with OUTPUT.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(summary[0]))
    writer.writeheader()
    writer.writerows(summary)

# Xuất danh sách các cặp tương đồng.
fields = [
    "case_a", "case_b",
    "category_a", "category_b",
    "source_a", "source_b",
    "same_source",
    "question_similarity", "answer_similarity"
]

with SIMILARITY.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=fields)
    writer.writeheader()
    writer.writerows(pairs)

# Đếm các cặp tương đồng khác nguồn.
cross_source = [
    p for p in pairs if not p["same_source"]
]

# Tạo báo cáo tổng hợp.
lines = [
    "===== DXA-FT STAGE 6.2 =====",
    "KNOWLEDGE COVERAGE AUDIT",
    "",
    f"Total cases: {len(records)}",
    f"Knowledge categories: {len(groups)}",
    f"Source groups: {len({source_group(r) for r in records})}",
    f"Compared pairs: {len(records)*(len(records)-1)//2}",
    f"High lexical similarity pairs: {len(pairs)}",
    f"Cross-source similarity pairs: {len(cross_source)}",
    "",
    "===== CATEGORY COVERAGE ====="
]

# Hiển thị kết quả từng nhóm.
for r in summary:
    lines.append(
        f"{r['category']} | "
        f"{r['case_count']} cases | "
        f"{r['independent_source_groups']} sources | "
        f"{r['recommended_strategy']}"
    )

# Liệt kê các cặp tương đồng khác nguồn.
lines.append("")
lines.append("===== CROSS-SOURCE SIMILARITY =====")

for p in cross_source:
    lines.append(
        f"{p['case_a']} <-> {p['case_b']} | "
        f"Q={p['question_similarity']} | "
        f"A={p['answer_similarity']}"
    )

# Ghi rõ giới hạn của phương pháp.
lines.extend([
    "",
    "NOTE: Lexical similarity is not semantic verification.",
    "NOTE: Split recommendations are preliminary.",
    "NOTE: No dataset split or training performed.",
    "",
    "STAGE 6.2 AUDIT EXECUTION: PASS"
])

# Lưu và hiển thị báo cáo.
REPORT.write_text("\n".join(lines), encoding="utf-8")
print("\n".join(lines))

print("\nCoverage CSV:", OUTPUT)
print("Similarity CSV:", SIMILARITY)
print("Report:", REPORT)
