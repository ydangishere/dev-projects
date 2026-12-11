import csv
import json
import re
import unicodedata
from pathlib import Path
from collections import Counter

DANA = Path(r"D:\dev-projects\dev-projects\dxa-automative-agent_dana\data")
FT = Path(r"D:\dev-projects\dev-projects\dxa-ft")
OUT = FT / "data" / "audit"

SOURCES = [
    "knowledge.json",
    "knowledge_batch2.json",
    "knowledge_expert.json",
    "knowledge_youtube_update.json",
]

STOPWORDS = set("""
va la cua cho trong voi khi bi duoc mot cac nhung thi neu da
co khong tren duoi tu den de bang tai ve can phai se la gi
""".split())

def normalize(text):
    text = unicodedata.normalize("NFD", str(text).lower())
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", " ", text).strip()

def tokens(text):
    return {
        w for w in normalize(text).split()
        if len(w) > 1 and w not in STOPWORDS
    }

def load_transcript(path):
    segments = []
    pattern = re.compile(r"^\s*\[(\d+)\]\s*(.*)$")

    for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        match = pattern.match(line)
        if match:
            segments.append({
                "time": int(match.group(1)),
                "text": match.group(2).strip()
            })

    return segments

def best_evidence(query, segments):
    query_tokens = tokens(query)

    if not query_tokens or not segments:
        return None, 0.0

    best = None
    best_score = 0.0

    # Ghép tối đa 3 đoạn liên tiếp để tìm bằng chứng.
    for i in range(len(segments)):
        for size in (1, 2, 3):
            window = segments[i:i + size]

            if not window:
                continue

            text = " ".join(s["text"] for s in window)
            found = tokens(text)

            # Tỷ lệ từ khóa của câu hỏi xuất hiện trong bằng chứng.
            score = len(query_tokens & found) / len(query_tokens)

            if score > best_score:
                best_score = score
                best = {
                    "time": window[0]["time"],
                    "text": text
                }

    return best, best_score

def classify(score):
    if score >= 0.45:
        return "candidate_match"
    if score >= 0.20:
        return "partial_match"
    return "not_found"

def main():
    OUT.mkdir(parents=True, exist_ok=True)

    # Đọc 4 nguồn Knowledge Base.
    cases = []

    for filename in SOURCES:
        path = DANA / filename
        data = json.loads(path.read_text(encoding="utf-8-sig"))

        for case in data.get("cases", []):
            cases.append({
                **case,
                "_source": filename
            })

    # Tạo chỉ mục transcript theo Video ID.
    transcript_files = list((DANA / "clean").rglob("*.txt"))
    transcript_index = {}

    for path in transcript_files:
        for video_id in re.findall(r"[A-Za-z0-9_-]{11}", path.stem):
            transcript_index.setdefault(video_id, []).append(path)

    # Cache transcript để không đọc lặp.
    cache = {}
    rows = []

    for case in cases:
        case_id = case.get("id", "")
        video_id = case.get("video_id")
        source = case["_source"]

        # Expert cases được giữ riêng theo xác nhận chủ sở hữu.
        if not video_id:
            for field in ("symptom", "cause", "fix"):
                rows.append({
                    "case_id": case_id,
                    "source": source,
                    "video_id": "",
                    "field": field,
                    "source_timestamp": "",
                    "evidence_timestamp": "",
                    "score": "",
                    "status": "owner_confirmed",
                    "transcript_file": "",
                    "evidence_text": ""
                })
            continue

        paths = transcript_index.get(video_id, [])

        if len(paths) != 1:
            for field in ("symptom", "cause", "fix"):
                rows.append({
                    "case_id": case_id,
                    "source": source,
                    "video_id": video_id,
                    "field": field,
                    "source_timestamp": case.get("t", ""),
                    "evidence_timestamp": "",
                    "score": 0,
                    "status": "transcript_missing_or_ambiguous",
                    "transcript_file": "",
                    "evidence_text": ""
                })
            continue

        path = paths[0]

        if path not in cache:
            cache[path] = load_transcript(path)

        segments = cache[path]

        for field in ("symptom", "cause", "fix"):
            query = case.get(field) or ""
            evidence, score = best_evidence(query, segments)

            rows.append({
                "case_id": case_id,
                "source": source,
                "video_id": video_id,
                "field": field,
                "source_timestamp": case.get("t", ""),
                "evidence_timestamp": evidence["time"] if evidence else "",
                "score": round(score, 3),
                "status": classify(score),
                "transcript_file": path.name,
                "evidence_text": evidence["text"] if evidence else ""
            })

    # Xuất báo cáo chi tiết.
    output = OUT / "evidence_matching.csv"

    with output.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    # Thống kê kết quả.
    print("\n===== EVIDENCE MATCHING SUMMARY =====")
    print("Total knowledge cases:", len(cases))
    print("Total evidence checks:", len(rows))
    print("Transcript files indexed:", len(cache))

    counts = Counter(row["status"] for row in rows)

    for status, count in sorted(counts.items()):
        print(f"{status}: {count}")

    print("\nReport:", output)

if __name__ == "__main__":
    main()
