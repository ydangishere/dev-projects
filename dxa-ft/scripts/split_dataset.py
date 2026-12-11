import csv
import json
import random
import unicodedata
from pathlib import Path
from collections import defaultdict, Counter

# Xác định thư mục dự án.
ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "data/audit/knowledge_map_112_v2.csv"
OUT = ROOT / "data/splits/stage_6_3"
AUDIT = ROOT / "data/audit"

# Cấu hình chia dataset.
TARGET = 6
SEED = 42
ATTEMPTS = 3000

# Chỉ lấy Validation/Test từ 5 nhóm lớn.
ELIGIBLE = {
    "engine_cylinder_crankcase",
    "carburetor_fuel",
    "cam_valve_timing",
    "clutch_transmission",
    "brake_wheel_chassis",
}

# Đọc toàn bộ 112 QA cases.
with INPUT.open(encoding="utf-8-sig", newline="") as f:
    records = list(csv.DictReader(f))

# Kiểm tra dữ liệu đầu vào.
assert len(records) == 112
assert len({r["case_id"] for r in records}) == 112

for r in records:
    for field in ("case_id", "question", "answer", "primary_category"):
        if not r.get(field, "").strip():
            raise ValueError(f"Missing {field}: {r.get('case_id')}")

# Chuẩn hóa câu hỏi để kiểm tra trùng lặp.
def normalize(text):
    return " ".join(
        unicodedata.normalize("NFC", text).casefold().split()
    )

# Xác định nhóm nguồn dữ liệu.
def source(r):
    return (r.get("video_id") or "").strip() or "EXPERT_SOURCE"

# Nhóm các case cùng video.
source_groups = defaultdict(list)

for r in records:
    source_groups[source(r)].append(r)

# Xác định tất cả nhóm kiến thức.
all_categories = {
    r["primary_category"] for r in records
}

assert len(all_categories) == 12

# Chỉ chọn nguồn thuộc hoàn toàn nhóm kiến thức lớn.
# Không lấy video chứa nhóm kiến thức hiếm ra khỏi Train.
candidates = [
    key for key, items in source_groups.items()
    if key != "EXPERT_SOURCE"
    and all(r["primary_category"] in ELIGIBLE for r in items)
    and len(items) <= TARGET
]

# Tạo danh sách case từ các nhóm nguồn.
def flatten(keys):
    return [
        r for key in keys
        for r in source_groups[key]
    ]

# Đếm số lượng case theo nhóm kiến thức.
def distribution(items):
    return Counter(r["primary_category"] for r in items)

# Chọn các nhóm nguồn để đạt đúng 6 case.
def select_holdout(pool, rng):
    pool = list(pool)
    rng.shuffle(pool)

    selected = []
    total = 0
    covered = set()

    while total < TARGET:
        available = [
            key for key in pool
            if key not in selected
            and total + len(source_groups[key]) <= TARGET
        ]

        if not available:
            return None

        # Ưu tiên tăng độ đa dạng kiến thức.
        def score(key):
            cats = {
                r["primary_category"]
                for r in source_groups[key]
            }
            return len(cats - covered)

        available.sort(key=score, reverse=True)

        # Thêm yếu tố ngẫu nhiên có seed cố định.
        key = rng.choice(available[:min(4, len(available))])

        selected.append(key)
        total += len(source_groups[key])

        covered.update(
            r["primary_category"]
            for r in source_groups[key]
        )

    return set(selected)

# Kiểm tra câu hỏi trùng giữa các tập.
def question_overlap(a, b):
    qa = {normalize(r["question"]) for r in a}
    qb = {normalize(r["question"]) for r in b}
    return bool(qa & qb)

# Tìm phương án chia tốt nhất.
rng = random.Random(SEED)
best = None
best_score = -1

for _ in range(ATTEMPTS):

    # Chọn Validation.
    val_keys = select_holdout(candidates, rng)

    if val_keys is None:
        continue

    # Chọn Test từ nguồn chưa dùng.
    remaining = [
        key for key in candidates
        if key not in val_keys
    ]

    test_keys = select_holdout(remaining, rng)

    if test_keys is None:
        continue

    # Các nguồn còn lại thuộc Train.
    train_keys = (
        set(source_groups)
        - val_keys
        - test_keys
    )

    train = flatten(sorted(train_keys))
    val = flatten(sorted(val_keys))
    test = flatten(sorted(test_keys))

    # Kiểm tra đúng số lượng mục tiêu.
    if (len(train), len(val), len(test)) != (100, 6, 6):
        continue

    # Train phải chứa đủ 12 nhóm kiến thức.
    train_dist = distribution(train)

    if set(train_dist) != all_categories:
        continue

    # Giữ tối thiểu 2 nguồn Train cho mỗi nhóm lớn.
    if any(
        len({
            source(r) for r in train
            if r["primary_category"] == cat
        }) < 2
        for cat in ELIGIBLE
    ):
        continue

    # Không cho phép câu hỏi trùng giữa các tập.
    if (
        question_overlap(train, val)
        or question_overlap(train, test)
        or question_overlap(val, test)
    ):
        continue

    # Ưu tiên Validation và Test bao phủ nhiều nhóm.
    val_dist = distribution(val)
    test_dist = distribution(test)

    score = (
        10 * len(val_dist)
        + 10 * len(test_dist)
        + 5 * len(set(val_dist) & set(test_dist))
    )

    # Lưu phương án tốt nhất.
    if score > best_score:
        best_score = score
        best = {
            "train": train,
            "validation": val,
            "test": test,
        }

# Dừng nếu không tìm được phương án hợp lệ.
if best is None:
    raise RuntimeError(
        "No valid 100/6/6 split found. "
        "Do not relax constraints automatically."
    )

# Kiểm tra không trùng Case ID và nguồn.
names = ["train", "validation", "test"]

for i, a in enumerate(names):
    for b in names[i+1:]:

        ids_a = {r["case_id"] for r in best[a]}
        ids_b = {r["case_id"] for r in best[b]}

        sources_a = {source(r) for r in best[a]}
        sources_b = {source(r) for r in best[b]}

        assert not ids_a & ids_b, "Case ID leakage"
        assert not sources_a & sources_b, "Source leakage"
        assert not question_overlap(best[a], best[b])

# Kiểm tra không mất case nào.
combined = [
    r for items in best.values()
    for r in items
]

assert len(combined) == 112

assert {r["case_id"] for r in combined} == {
    r["case_id"] for r in records
}

# Tạo thư mục output riêng.
OUT.mkdir(parents=True, exist_ok=True)

# Xuất từng tập dưới dạng JSONL.
for name, items in best.items():

    path = OUT / f"{name}.jsonl"

    with path.open("w", encoding="utf-8") as f:
        for r in items:

            # Giữ nguyên câu hỏi và câu trả lời.
            # Giữ metadata để truy vết nguồn.
            item = {
                "case_id": r["case_id"],
                "video_id": r.get("video_id", ""),
                "category": r["primary_category"],
                "question": r["question"],
                "answer": r["answer"],
            }

            f.write(
                json.dumps(item, ensure_ascii=False) + "\n"
            )

# Xuất manifest đầy đủ để kiểm tra lại.
manifest = [
    {**r, "split": name}
    for name, items in best.items()
    for r in items
]

manifest_path = OUT / "split_manifest.csv"

with manifest_path.open(
    "w", encoding="utf-8-sig", newline=""
) as f:

    writer = csv.DictWriter(
        f, fieldnames=list(manifest[0])
    )

    writer.writeheader()
    writer.writerows(manifest)

# Tạo báo cáo tổng hợp.
lines = [
    "===== DXA-FT STAGE 6.3 =====",
    "GROUP-AWARE DATASET SPLIT",
    "",
    f"Total cases: {len(combined)}",
    f"Train: {len(best['train'])}",
    f"Validation: {len(best['validation'])}",
    f"Test: {len(best['test'])}",
    "",
    "===== KNOWLEDGE DISTRIBUTION =====",
    f"{'Category':35} {'Train':>6} {'Val':>6} {'Test':>6}",
]

# Hiển thị phân bố kiến thức của từng tập.
for cat in sorted(all_categories):

    counts = [
        distribution(best[name]).get(cat, 0)
        for name in names
    ]

    lines.append(
        f"{cat:35} "
        f"{counts[0]:6} "
        f"{counts[1]:6} "
        f"{counts[2]:6}"
    )

# Liệt kê Case ID trong từng tập.
for name in names:
    lines.append("")
    lines.append(f"===== {name.upper()} CASE IDS =====")
    lines.append(", ".join(
        r["case_id"] for r in best[name]
    ))

# Ghi kết quả kiểm tra.
lines.extend([
    "",
    "===== INTEGRITY CHECK =====",
    "Missing cases: 0",
    "Cross-split case ID overlap: 0",
    "Cross-split source overlap: 0",
    "Cross-split exact question overlap: 0",
    "Train knowledge coverage: 12/12 categories",
    "Rare categories retained in Train: PASS",
    "Original QA content modified: NO",
    "Semantic leakage fully verified: NO",
    "Training performed: NO",
    "",
    "STAGE 6.3 DATASET SPLIT: PASS",
])

# Lưu báo cáo.
report = AUDIT / "dataset_split_report.txt"
report.write_text("\n".join(lines), encoding="utf-8")

# Hiển thị kết quả.
print("\n".join(lines))
print("\nOutput directory:", OUT)
print("Report:", report)
