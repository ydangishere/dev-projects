import csv
import json
import re
import urllib.request
import unicodedata
from pathlib import Path
from collections import Counter

# Xác định thư mục dự án.
ROOT = Path(__file__).resolve().parents[1]

# Khai báo thư mục transcript gốc.
TRANSCRIPTS = Path(
    r"D:\dev-projects\dev-projects\dxa-automative-agent_dana\data\clean"
)

# Khai báo file QA đầu vào.
INPUT = ROOT / "data/audit/semantic_review_112.csv"

# Khai báo checkpoint cũ.
OUTPUT = ROOT / "data/audit/semantic_review_ollama.csv"

# Sử dụng model Gemma3 đã cài.
MODEL = "gemma3:4b"

# Kết nối Ollama local.
URL = "http://localhost:11434/api/chat"

# Các trạng thái được phép.
VALID = {
    "supported",
    "partial",
    "contradicted",
    "insufficient"
}


# Chuẩn hóa tiếng Việt để tìm transcript.
def normalize(text):
    text = str(text).lower().replace("đ", "d")
    text = unicodedata.normalize("NFD", text)
    text = "".join(
        c for c in text
        if unicodedata.category(c) != "Mn"
    )
    return re.sub(r"[^a-z0-9]+", " ", text)


# Tách từ khóa để tìm bằng chứng.
def tokens(text):
    stop = set(
        "va la cua cho trong voi khi bi duoc mot cac nhung thi".split()
    )
    return {
        word for word in normalize(text).split()
        if len(word) > 2 and word not in stop
    }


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


# Tìm các đoạn transcript liên quan đến QA.
def retrieve_evidence(question, answer, segments):
    query = tokens(question) | tokens(answer)
    scored = []

    for index, segment in enumerate(segments):
        content = tokens(segment["text"])

        score = (
            len(query & content) / len(query)
            if query else 0
        )

        scored.append((score, index))

    best = sorted(
        scored,
        reverse=True
    )[:6]

    indexes = set()

    for score, index in best:
        if score > 0:
            indexes.update(
                range(
                    max(0, index - 1),
                    min(len(segments), index + 2)
                )
            )

    return [
        segments[index]
        for index in sorted(indexes)
    ]


# Gọi Gemma và xử lý JSON không hợp lệ.
def ask_gemma(question, answer, evidence):

    context = "\n".join(
        f"[{item['time']}] {item['text']}"
        for item in evidence
    )

    # Thử tối đa hai lần nếu model trả JSON lỗi.
    for attempt in range(2):

        prompt = f"""
Đánh giá câu trả lời dựa trên transcript.

QUESTION:
{question}

ANSWER:
{answer}

TRANSCRIPT:
{context}

Chỉ sử dụng transcript.
Không tự suy diễn.
Không bổ sung kiến thức bên ngoài.

assessment phải là một trong:
supported, partial, contradicted, insufficient.

Trả về JSON hợp lệ với đúng 5 trường:
{{
  "assessment": "supported",
  "confidence": 80,
  "reason": "Giải thích tiếng Việt",
  "evidence_quote": "Trích nguyên văn",
  "evidence_timestamp": null
}}

Không viết Markdown hoặc văn bản ngoài JSON.
"""

        payload = {
            "model": MODEL,
            "messages": [
                {"role": "user", "content": prompt}
            ],
            "format": "json",
            "stream": False,
            "options": {
                "temperature": 0,
                "num_predict": 512
            }
        }

        request = urllib.request.Request(
            URL,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"}
        )

        with urllib.request.urlopen(
            request,
            timeout=300
        ) as response:
            result = json.loads(response.read())

        content = result["message"]["content"]

        # Thử đọc JSON trực tiếp.
        try:
            data = json.loads(content)
        except json.JSONDecodeError:

            # Thử trích phần JSON trong nội dung trả về.
            match = re.search(r"\{.*\}", content, re.S)

            if not match:
                continue

            try:
                data = json.loads(match.group())
            except json.JSONDecodeError:
                continue

        # Kiểm tra cấu trúc JSON.
        if not isinstance(data, dict):
            continue

        if data.get("assessment") not in VALID:
            continue

        return data

    # Không dừng toàn bộ pipeline nếu model tiếp tục lỗi.
    return {
        "assessment": "invalid_json",
        "confidence": 0,
        "reason": "Gemma trả JSON không hợp lệ sau hai lần thử.",
        "evidence_quote": "",
        "evidence_timestamp": None
    }


# Lưu checkpoint sau mỗi record.
def save_checkpoint(results, fields):
    with OUTPUT.open(
        "w",
        encoding="utf-8-sig",
        newline=""
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fields,
            extrasaction="ignore"
        )

        writer.writeheader()
        writer.writerows(results)


def main():

    # Đọc dataset đầu vào.
    with INPUT.open(
        encoding="utf-8-sig",
        newline=""
    ) as file:
        records = list(csv.DictReader(file))

    # Đọc checkpoint đã có.
    with OUTPUT.open(
        encoding="utf-8-sig",
        newline=""
    ) as file:
        old_results = list(csv.DictReader(file))

    # Giữ nguyên kết quả đã hoàn thành.
    results = old_results.copy()

    # Tạo danh sách ID đã xử lý.
    completed = {
        row["case_id"]
        for row in old_results
    }

    # Xây dựng chỉ mục transcript.
    transcript_index = {
        path.stem: path
        for path in TRANSCRIPTS.rglob("*.txt")
    }

    # Cache transcript.
    cache = {}

    # Khai báo các cột kết quả.
    extra_fields = [
        "ai_assessment",
        "ai_confidence",
        "ai_reason",
        "ai_evidence_quote",
        "ai_evidence_timestamp"
    ]

    fields = list(records[0].keys()) + extra_fields

    # Tính số records còn phải chạy.
    pending = [
        item for item in records
        if item.get("case_id") not in completed
    ]

    print("===== DXA-FT RESUME =====")
    print("Previously completed:", len(completed))
    print("Remaining:", len(pending))

    # Tiếp tục xử lý records chưa có trong checkpoint.
    for number, item in enumerate(pending, 1):

        case_id = item.get("case_id", "")
        video_id = item.get("video_id", "")

        print(
            f"\n[{number}/{len(pending)}] Reviewing {case_id}",
            flush=True
        )

        try:
            # Tìm transcript tương ứng.
            path = transcript_index.get(video_id)

            if not path:
                assessment = {
                    "assessment": "owner_or_source_review",
                    "confidence": "",
                    "reason": "Transcript unavailable or owner evidence.",
                    "evidence_quote": "",
                    "evidence_timestamp": ""
                }

            else:
                # Đọc transcript một lần và lưu cache.
                if path not in cache:
                    cache[path] = load_transcript(path)

                segments = cache[path]

                # Truy xuất bằng chứng.
                evidence = retrieve_evidence(
                    item.get("question", ""),
                    item.get("answer", ""),
                    segments
                )

                # Chạy đánh giá AI.
                if evidence:
                    assessment = ask_gemma(
                        item.get("question", ""),
                        item.get("answer", ""),
                        evidence
                    )
                else:
                    assessment = {
                        "assessment": "insufficient",
                        "confidence": 0,
                        "reason": "Không tìm thấy bằng chứng liên quan.",
                        "evidence_quote": "",
                        "evidence_timestamp": None
                    }

                # Chỉ giữ timestamp thực sự có trong evidence.
                timestamp = assessment.get("evidence_timestamp")

                valid_times = {
                    segment["time"]
                    for segment in evidence
                }

                if timestamp is not None and str(timestamp) in {
                    str(value) for value in valid_times
                }:
                    timestamp = int(timestamp)
                else:
                    timestamp = ""

                assessment["evidence_timestamp"] = timestamp

                # Kiểm tra trích dẫn có thực sự nằm trong transcript.
                quote = assessment.get("evidence_quote", "")

                transcript_text = normalize(
                    " ".join(segment["text"] for segment in evidence)
                )

                if quote and normalize(quote) not in transcript_text:
                    assessment["evidence_quote"] = ""

            # Ghép kết quả với QA gốc.
            row = {
                **item,
                "ai_assessment": assessment["assessment"],
                "ai_confidence": assessment.get("confidence", ""),
                "ai_reason": assessment.get("reason", ""),
                "ai_evidence_quote": assessment.get("evidence_quote", ""),
                "ai_evidence_timestamp": assessment.get(
                    "evidence_timestamp", ""
                )
            }

        except Exception as error:

            # Ghi nhận lỗi riêng, không làm mất tiến trình.
            row = {
                **item,
                "ai_assessment": "processing_error",
                "ai_confidence": 0,
                "ai_reason": str(error),
                "ai_evidence_quote": "",
                "ai_evidence_timestamp": ""
            }

        # Thêm record vào kết quả.
        results.append(row)

        # Lưu checkpoint ngay sau mỗi record.
        save_checkpoint(results, fields)

        print(
            "Result:",
            row["ai_assessment"],
            flush=True
        )

    # Thống kê toàn bộ kết quả.
    counts = Counter(
        row["ai_assessment"]
        for row in results
    )

    print("\n===== DXA-FT AI REVIEW SUMMARY =====")
    print("Total input:", len(records))
    print("Total completed:", len(results))
    print("Transcript files cached:", len(cache))

    for status, count in sorted(counts.items()):
        print(f"{status}: {count}")

    print("\nOutput:", OUTPUT)
    print("RESUME REVIEW COMPLETED")


if __name__ == "__main__":
    main()
