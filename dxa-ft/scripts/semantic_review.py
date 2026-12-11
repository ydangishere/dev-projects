import csv
import json
import re
from pathlib import Path

# Xác định thư mục dự án.
ROOT = Path(__file__).resolve().parents[1]

# Đường dẫn tới dữ liệu gốc DXA DANA.
DANA = Path(
    r"D:\dev-projects\dev-projects\dxa-automative-agent_dana\data"
)

# File QA cần review.
INPUT = ROOT / "data/audit/semantic_review_112.csv"

# File transcript gốc.
TRANSCRIPT_ROOT = DANA / "clean"

# File báo cáo kết quả.
OUTPUT = ROOT / "data/audit/semantic_review_results.csv"

def normalize(text):
    # Chuẩn hóa chữ thường và khoảng trắng.
    return re.sub(r"\s+", " ", str(text).lower()).strip()

def load_transcript(path):
    # Đọc transcript và giữ timestamp.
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
    # Dừng nếu không tìm thấy file đầu vào.
    if not INPUT.exists():
        raise FileNotFoundError(INPUT)

    # Đọc danh sách 112 QA pairs.
    with INPUT.open(
        encoding="utf-8-sig",
        newline=""
    ) as f:
        records = list(csv.DictReader(f))

    # Tạo chỉ mục transcript theo tên file.
    transcript_index = {
        path.stem: path
        for path in TRANSCRIPT_ROOT.rglob("*.txt")
    }

    # Cache để không đọc lại transcript nhiều lần.
    cache = {}

    # Lưu kết quả review.
    results = []

    for item in records:
        # Lấy thông tin QA.
        case_id = item.get("case_id", "")
        video_id = item.get("video_id", "")
        question = item.get("question", "")
        answer = item.get("answer", "")

        # Xác định transcript tương ứng.
        path = transcript_index.get(video_id)

        # Chuẩn bị kết quả mặc định.
        status = "needs_review"
        evidence = ""
        timestamp = ""

        if not path:
            status = "transcript_missing"

        else:
            # Đọc transcript nếu chưa có trong cache.
            if path not in cache:
                cache[path] = load_transcript(path)

            segments = cache[path]

            # Tìm nội dung có từ khóa liên quan.
            answer_words = {
                word for word in normalize(answer).split()
                if len(word) > 2
            }

            best_score = 0
            best_segment = None

            for segment in segments:
                # So sánh từ khóa câu trả lời với transcript.
                segment_words = set(
                    normalize(segment["text"]).split()
                )

                score = len(
                    answer_words & segment_words
                )

                if score > best_score:
                    best_score = score
                    best_segment = segment

            if best_segment:
                evidence = best_segment["text"]
                timestamp = best_segment["time"]

        # Không tự động xác nhận tính đúng chuyên môn.
        # Kết quả này chỉ là gợi ý để người review kiểm tra.
        results.append({
            "case_id": case_id,
            "video_id": video_id,
            "question": question,
            "answer": answer,
            "candidate_timestamp": timestamp,
            "evidence_text": evidence,
            "review_status": status,
            "review_note": "Requires semantic verification"
        })

    # Xuất báo cáo CSV.
    with OUTPUT.open(
        "w",
        encoding="utf-8-sig",
        newline=""
    ) as f:
        writer = csv.DictWriter(
            f,
            fieldnames=results[0].keys()
        )
        writer.writeheader()
        writer.writerows(results)

    # Hiển thị thống kê.
    print("SEMANTIC REVIEW PREPARATION: PASS")
    print("Total records:", len(results))
    print("Transcript files cached:", len(cache))
    print("Output:", OUTPUT)

if __name__ == "__main__":
    main()
