import csv
import re
import unicodedata
from pathlib import Path

# Xác định thư mục dự án.
ROOT = Path(__file__).resolve().parents[1]

# Khai báo thư mục transcript DXA DANA.
TRANSCRIPTS = Path(
    r"D:\dev-projects\dev-projects\dxa-automative-agent_dana\data\clean"
)

# File kết quả Semantic Review.
INPUT = ROOT / "data/audit/semantic_review_ollama.csv"

# File review packet đầu ra.
OUTPUT = ROOT / "data/audit/semantic_review_followup.csv"


# Chuẩn hóa văn bản để tìm kiếm.
def normalize(text):
    text = str(text).lower().replace("đ", "d")
    text = unicodedata.normalize("NFD", text)
    text = "".join(
        c for c in text
        if unicodedata.category(c) != "Mn"
    )
    return re.sub(r"[^a-z0-9]+", " ", text)


# Đọc transcript và giữ timestamp.
def load_transcript(path):
    segments = []

    for line in path.read_text(
        encoding="utf-8-sig",
        errors="replace"
    ).splitlines():

        match = re.match(r"^\s*\[(\d+)\]\s*(.*)$", line)

        if match:
            segments.append({
                "time": int(match.group(1)),
                "text": match.group(2).strip()
            })

    return segments


# Đọc kết quả Semantic Review.
with INPUT.open(
    encoding="utf-8-sig",
    newline=""
) as file:
    records = list(csv.DictReader(file))


# Tạo chỉ mục transcript theo Video ID.
transcript_index = {
    path.stem: path
    for path in TRANSCRIPTS.rglob("*.txt")
}


# Chọn các trường hợp cần review thêm.
review_records = []

for item in records:

    status = item.get("ai_assessment", "")
    quote = item.get("ai_evidence_quote", "").strip()
    timestamp = item.get("ai_evidence_timestamp", "").strip()

    # Lấy các case partial và owner cần xác nhận.
    needs_review = status in {
        "partial",
        "owner_or_source_review",
        "contradicted",
        "insufficient",
        "invalid_json",
        "processing_error"
    }

    # Kiểm tra thêm supported nhưng thiếu bằng chứng.
    if status == "supported" and (not quote or not timestamp):
        needs_review = True

    if not needs_review:
        continue

    video_id = item.get("video_id", "")
    path = transcript_index.get(video_id)

    context = ""
    transcript_status = "not_available"

    if path:
        segments = load_transcript(path)
        transcript_status = "found"

        # Nếu có timestamp, lấy ngữ cảnh quanh timestamp.
        if timestamp.isdigit():
            point = int(timestamp)

            selected = [
                segment for segment in segments
                if point - 60 <= segment["time"] <= point + 90
            ]

        else:
            # Nếu chưa có timestamp, tìm các đoạn liên quan.
            keywords = set(
                normalize(
                    item.get("question", "") + " " +
                    item.get("answer", "")
                ).split()
            )

            scored = []

            for segment in segments:
                words = set(normalize(segment["text"]).split())
                score = len(keywords & words)

                if score:
                    scored.append((score, segment))

            selected = [
                segment for score, segment
                in sorted(scored, key=lambda x: x[0], reverse=True)[:8]
            ]

            selected.sort(key=lambda x: x["time"])

        # Ghép transcript thành nội dung review.
        context = "\n".join(
            f"[{segment['time']}] {segment['text']}"
            for segment in selected
        )

    # Giữ nguyên nội dung QA và thêm bằng chứng.
    review_records.append({
        "case_id": item.get("case_id", ""),
        "video_id": video_id,
        "question": item.get("question", ""),
        "answer": item.get("answer", ""),
        "ai_assessment": status,
        "ai_confidence": item.get("ai_confidence", ""),
        "ai_reason": item.get("ai_reason", ""),
        "ai_evidence_quote": quote,
        "ai_evidence_timestamp": timestamp,
        "transcript_status": transcript_status,
        "transcript_file": path.name if path else "",
        "transcript_context": context
    })


# Xuất review packet.
if review_records:
    with OUTPUT.open(
        "w",
        encoding="utf-8-sig",
        newline=""
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=review_records[0].keys()
        )

        writer.writeheader()
        writer.writerows(review_records)

# Hiển thị thống kê.
print("\n===== FOLLOWUP EVIDENCE PACKET =====")
print("Total input:", len(records))
print("Review records:", len(review_records))
print(
    "Transcript found:",
    sum(x["transcript_status"] == "found" for x in review_records)
)
print(
    "Transcript missing:",
    sum(x["transcript_status"] != "found" for x in review_records)
)
print("Output:", OUTPUT)

