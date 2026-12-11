import csv
import json
import re
import urllib.request
import urllib.error
import unicodedata
from pathlib import Path

# Xác định thư mục DXA-FT.
ROOT = Path(__file__).resolve().parents[1]

# Khai báo thư mục transcript DXA DANA.
TRANSCRIPT_ROOT = Path(
    r"D:\dev-projects\dev-projects\dxa-automative-agent_dana\data\clean"
)

# Khai báo file QA đầu vào.
INPUT = ROOT / "data/audit/semantic_review_112.csv"

# Khai báo file kết quả riêng, không ghi đè dữ liệu gốc.
OUTPUT = ROOT / "data/audit/semantic_review_ollama.csv"

# Chọn model chạy local.
MODEL = "gemma3:4b"

# Địa chỉ Ollama local.
OLLAMA_URL = "http://localhost:11434/api/chat"

# Loại bỏ các từ phổ biến ít giá trị khi tìm evidence.
STOPWORDS = set("""
va la cua cho trong voi khi bi duoc mot cac nhung thi da
co khong tren duoi tu den de bang tai ve can phai se
""".split())


def normalize(text):
    # Chuyển tiếng Việt về dạng không dấu để tìm từ khóa.
    text = str(text).lower().replace("đ", "d")
    text = unicodedata.normalize("NFD", text)
    text = "".join(
        c for c in text
        if unicodedata.category(c) != "Mn"
    )
    return re.sub(r"[^a-z0-9]+", " ", text)


def tokens(text):
    # Tách từ và loại bỏ stopwords.
    return {
        word for word in normalize(text).split()
        if len(word) > 2 and word not in STOPWORDS
    }


def load_transcript(path):
    # Đọc transcript, giữ nguyên timestamp và nội dung.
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


def retrieve_evidence(question, answer, segments):
    # Kết hợp từ khóa câu hỏi và câu trả lời.
    query = tokens(question) | tokens(answer)

    # Tính điểm liên quan cho từng đoạn transcript.
    scored = []

    for index, segment in enumerate(segments):
        content = tokens(segment["text"])

        # Đo tỷ lệ từ khóa truy vấn xuất hiện trong đoạn.
        score = (
            len(query & content) / len(query)
            if query else 0
        )

        scored.append((score, index))

    # Lấy tối đa 6 đoạn liên quan nhất.
    best = sorted(
        scored,
        key=lambda item: item[0],
        reverse=True
    )[:6]

    # Thêm đoạn lân cận để giữ ngữ cảnh.
    indexes = set()

    for score, index in best:
        if score > 0:
            indexes.update(
                range(
                    max(0, index - 1),
                    min(len(segments), index + 2)
                )
            )

    # Trả về bằng chứng theo thứ tự thời gian.
    evidence = [
        segments[index]
        for index in sorted(indexes)
    ]

    return evidence


def ask_gemma(question, answer, evidence):
    # Chuyển transcript thành ngữ cảnh cho model.
    context = "\n".join(
        f"[{item['time']}] {item['text']}"
        for item in evidence
    )

    # Yêu cầu model đánh giá dựa trên bằng chứng.
    prompt = f"""
Bạn là chuyên gia kiểm định dữ liệu fine-tuning DXA-FT.

Nhiệm vụ:
Đánh giá câu trả lời có được transcript hỗ trợ hay không.

QUESTION:
{question}

PROPOSED ANSWER:
{answer}

TRANSCRIPT EVIDENCE:
{context}

Quy tắc:
1. Chỉ dựa vào transcript được cung cấp.
2. Không tự bổ sung kiến thức bên ngoài.
3. Không suy diễn nguyên nhân hoặc cách sửa nếu transcript không nói.
4. Nếu bằng chứng chỉ hỗ trợ một phần, chọn partial.
5. Nếu bằng chứng mâu thuẫn với câu trả lời, chọn contradicted.
6. Nếu không đủ bằng chứng, chọn insufficient.
7. Không được tự tạo timestamp hoặc trích dẫn.
8. Phân biệt thông tin trực tiếp từ video với suy luận.

Trả về JSON:
{{
  "assessment": "supported | partial | contradicted | insufficient",
  "confidence": 0,
  "reason": "Giải thích ngắn gọn bằng tiếng Việt",
  "evidence_quote": "Trích nguyên văn transcript hoặc để trống",
  "evidence_timestamp": null
}}
"""

    # Gửi yêu cầu đến Ollama local.
    payload = {
        "model": MODEL,
        "messages": [
            {
                "role": "user",
                "content": prompt
            }
        ],
        "format": "json",
        "stream": False,
        "options": {
            "temperature": 0
        }
    }

    request = urllib.request.Request(
        OLLAMA_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"}
    )

    # Nhận kết quả từ Gemma.
    with urllib.request.urlopen(
        request,
        timeout=300
    ) as response:
        result = json.loads(response.read())

    # Phân tích JSON model trả về.
    content = result["message"]["content"]

    return json.loads(content)


def main():
    # Kiểm tra file đầu vào.
    if not INPUT.exists():
        raise FileNotFoundError(INPUT)

    # Đọc toàn bộ QA records.
    with INPUT.open(
        encoding="utf-8-sig",
        newline=""
    ) as file:
        records = list(csv.DictReader(file))

    # Tạo chỉ mục transcript theo Video ID.
    transcript_index = {}

    for path in TRANSCRIPT_ROOT.rglob("*.txt"):
        transcript_index[path.stem] = path

    # Cache transcript để tránh đọc lặp.
    cache = {}

    # Lưu kết quả review.
    results = []

    # Duyệt qua từng QA pair.
    for number, item in enumerate(records, 1):

        case_id = item.get("case_id", "")
        video_id = item.get("video_id", "")

        print(
            f"\n[{number}/{len(records)}] "
            f"Reviewing {case_id}..."
        )

        path = transcript_index.get(video_id)

        # Không có video thì giữ riêng để xử lý.
        if not path:
            results.append({
                **item,
                "ai_assessment": "owner_or_source_review",
                "ai_confidence": "",
                "ai_reason": "Transcript unavailable or owner evidence",
                "ai_evidence_quote": "",
                "ai_evidence_timestamp": ""
            })
            continue

        # Nạp transcript nếu chưa có trong cache.
        if path not in cache:
            cache[path] = load_transcript(path)

        segments = cache[path]

        # Tìm bằng chứng liên quan.
        evidence = retrieve_evidence(
            item.get("question", ""),
            item.get("answer", ""),
            segments
        )

        # Không đủ evidence thì không gọi model.
        if not evidence:
            assessment = {
                "assessment": "insufficient",
                "confidence": 0,
                "reason": "Không tìm được đoạn transcript liên quan.",
                "evidence_quote": "",
                "evidence_timestamp": None
            }
        else:
            # Nhờ Gemma đánh giá nội dung.
            assessment = ask_gemma(
                item.get("question", ""),
                item.get("answer", ""),
                evidence
            )

        # Kiểm tra timestamp model trả về.
        timestamp = assessment.get("evidence_timestamp")
        valid_times = {segment["time"] for segment in evidence}

        if timestamp not in valid_times:
            timestamp = ""

        # Không tự động coi kết quả AI là verified.
        results.append({
            **item,
            "ai_assessment": assessment.get(
                "assessment", "insufficient"
            ),
            "ai_confidence": assessment.get("confidence", ""),
            "ai_reason": assessment.get("reason", ""),
            "ai_evidence_quote": assessment.get(
                "evidence_quote", ""
            ),
            "ai_evidence_timestamp": timestamp
        })

        print(
            "Assessment:",
            assessment.get("assessment", "unknown")
        )

        # Lưu checkpoint sau mỗi record.
        with OUTPUT.open(
            "w",
            encoding="utf-8-sig",
            newline=""
        ) as file:
            writer = csv.DictWriter(
                file,
                fieldnames=results[0].keys()
            )
            writer.writeheader()
            writer.writerows(results)

    # Thống kê kết quả cuối.
    from collections import Counter

    counts = Counter(
        row["ai_assessment"]
        for row in results
    )

    print("\n===== DXA-FT AI REVIEW SUMMARY =====")
    print("Total QA records:", len(records))
    print("Transcript files:", len(cache))

    for status, count in sorted(counts.items()):
        print(f"{status}: {count}")

    print("\nOutput:", OUTPUT)
    print("AI REVIEW COMPLETED")


if __name__ == "__main__":
    main()
