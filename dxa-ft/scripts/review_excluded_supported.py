import csv
import re
from pathlib import Path

# Xác định thư mục dự án DXA-FT.
ROOT = Path(__file__).resolve().parents[1]

# Khai báo thư mục transcript gốc.
DANA = Path(
    r"D:\dev-projects\dev-projects\dxa-automative-agent_dana\data\clean"
)

# Khai báo file kết quả Semantic Review.
INPUT = ROOT / "data/audit/semantic_review_ollama.csv"

# Khai báo báo cáo đối chiếu mới.
OUTPUT = ROOT / "data/audit/excluded_supported_review.txt"

# Ba case cần kiểm tra.
TARGET_IDS = {"C93", "C109", "C123"}

def load_transcript(path):
    # Đọc transcript và giữ nguyên timestamp.
    segments = []

    for line in path.read_text(
        encoding="utf-8-sig",
        errors="replace"
    ).splitlines():

        # Nhận diện timestamp dạng [giây].
        match = re.match(r"^\s*\[(\d+)\]\s*(.*)$", line)

        if match:
            segments.append({
                "time": int(match.group(1)),
                "text": match.group(2).strip()
            })

    return segments


def main():
    # Đọc dữ liệu QA đã được AI đánh giá.
    with INPUT.open(
        encoding="utf-8-sig",
        newline=""
    ) as file:
        records = list(csv.DictReader(file))

    # Tạo chỉ mục transcript theo Video ID.
    transcript_index = {
        path.stem: path
        for path in DANA.rglob("*.txt")
    }

    # Chuẩn bị nội dung báo cáo.
    report = []

    # Duyệt qua ba case cần đối chiếu.
    for case_id in sorted(TARGET_IDS):
        item = next(
            (x for x in records if x["case_id"] == case_id),
            None
        )

        if item is None:
            report.append(f"CASE {case_id}: NOT FOUND")
            continue

        # Lấy Video ID và timestamp do Gemma đề xuất.
        video_id = item.get("video_id", "")
        timestamp = item.get("ai_evidence_timestamp", "")
        path = transcript_index.get(video_id)

        # Ghi thông tin QA gốc.
        report.extend([
            "\n" + "=" * 70,
            f"CASE: {case_id}",
            f"VIDEO ID: {video_id}",
            f"AI ASSESSMENT: {item.get('ai_assessment')}",
            f"AI CONFIDENCE: {item.get('ai_confidence')}",
            "",
            "QUESTION:",
            item.get("question", ""),
            "",
            "PROPOSED ANSWER:",
            item.get("answer", ""),
            "",
            "GEMMA EVIDENCE QUOTE:",
            item.get("ai_evidence_quote", ""),
            "",
            f"GEMMA TIMESTAMP: {timestamp}",
        ])

        # Dừng riêng case nếu không tìm thấy transcript.
        if not path:
            report.append("TRANSCRIPT: NOT FOUND")
            continue

        # Đọc transcript gốc.
        segments = load_transcript(path)

        # Kiểm tra timestamp có hợp lệ không.
        if not timestamp.isdigit():
            report.append("TIMESTAMP: INVALID OR EMPTY")
            continue

        point = int(timestamp)

        # Lấy 90 giây trước và 120 giây sau timestamp.
        context = [
            segment for segment in segments
            if point - 90 <= segment["time"] <= point + 120
        ]

        # Xuất transcript gốc để đối chiếu.
        report.extend([
            "",
            f"TRANSCRIPT FILE: {path.name}",
            "ORIGINAL TRANSCRIPT CONTEXT:"
        ])

        for segment in context:
            report.append(
                f"[{segment['time']}] {segment['text']}"
            )

        # Đánh dấu kết quả chờ kiểm tra.
        report.extend([
            "",
            "REVIEW DECISION: PENDING",
            "REVIEW NOTE: Compare answer against original transcript.",
        ])

    # Ghi báo cáo ra file TXT.
    OUTPUT.write_text(
        "\n".join(report),
        encoding="utf-8-sig"
    )

    # Hiển thị kết quả.
    print("\n===== EXCLUDED CASE REVIEW =====")
    print("Cases requested:", len(TARGET_IDS))
    print("Report:", OUTPUT)
    print("EXTRACTION: PASS")


if __name__ == "__main__":
    main()
