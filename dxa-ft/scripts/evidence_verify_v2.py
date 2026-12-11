import csv
import json
import re
import unicodedata
from pathlib import Path
from collections import Counter

DANA = Path(r"D:\dev-projects\dev-projects\dxa-automative-agent_dana\data")
OUT = Path(r"D:\dev-projects\dev-projects\dxa-ft\data\audit")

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
    text = "".join(
        c for c in text
        if unicodedata.category(c) != "Mn"
    )
    return re.sub(r"[^a-z0-9]+", " ", text).strip()

def tokens(text):
    return {
        w for w in normalize(text).split()
        if len(w) > 1 and w not in STOPWORDS
    }

def load_transcript(path):
    segments = []
    pattern = re.compile(r"^\s*\[(\d+)\]\s*(.*)$")

    for line in path.read_text(
        encoding="utf-8-sig", errors="replace"
    ).splitlines():
        match = pattern.match(line)
        if match:
            segments.append({
                "time": int(match.group(1)),
                "text": match.group(2).strip()
            })

    return segments

def find_evidence(query, segments, source_time, radius):
    query_tokens = tokens(query)

    if not query_tokens or source_time is None:
        return None, 0.0

    local = [
        s for s in segments
        if abs(s["time"] - source_time) <= radius
    ]

    best = None
    best_score = 0.0

    # So sánh các cửa sổ gồm tối đa 3 đoạn liên tiếp.
    for i in range(len(local)):
        for size in (1, 2, 3):
            window = local[i:i + size]
            if not window:
                continue

            evidence_text = " ".join(
                s["text"] for s in window
            )
            found = tokens(evidence_text)

            score = (
                len(query_tokens & found) /
                len(query_tokens)
            )

            if score > best_score:
                best_score = score
                best = {
                    "time": window[0]["time"],
                    "text": evidence_text
                }

    return best, best_score

def main():
    OUT.mkdir(parents=True, exist_ok=True)

    # Nạp Knowledge Cases từ dữ liệu gốc, chỉ đọc.
    cases = []

    for filename in SOURCES:
        path = DANA / filename
        data = json.loads(
            path.read_text(encoding="utf-8-sig")
        )

        for case in data.get("cases", []):
            cases.append({
                **case,
                "_source": filename
            })

    # Tạo chỉ mục transcript.
    transcript_index = {}

    for path in (DANA / "clean").rglob("*.txt"):
        for video_id in re.findall(
            r"[A-Za-z0-9_-]{11}", path.stem
        ):
            transcript_index.setdefault(
                video_id, []
            ).append(path)

    cache = {}
    rows = []

    for case in cases:
        case_id = case.get("id", "")
        video_id = case.get("video_id")
        source = case["_source"]

        # Expert cases không có video nguồn.
        if not video_id:
            for field in ("symptom", "cause", "fix"):
                rows.append({
                    "case_id": case_id,
                    "source": source,
                    "video_id": "",
                    "field": field,
                    "source_timestamp": "",
                    "evidence_timestamp": "",
                    "delta_seconds": "",
                    "score": "",
                    "status": "owner_confirmed_by_user",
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
                    "delta_seconds": "",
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

        raw_time = case.get("t")
        source_time = (
            int(raw_time)
            if raw_time is not None
            and str(raw_time).strip() != ""
            else None
        )

        for field in ("symptom", "cause", "fix"):
            query = case.get(field) or ""

            if source_time is None:
                rows.append({
                    "case_id": case_id,
                    "source": source,
                    "video_id": video_id,
                    "field": field,
                    "source_timestamp": "",
                    "evidence_timestamp": "",
                    "delta_seconds": "",
                    "score": 0,
                    "status": "missing_source_timestamp",
                    "transcript_file": path.name,
                    "evidence_text": ""
                })
                continue

            # Ưu tiên tìm trong khoảng +/-120 giây.
            evidence, score = find_evidence(
                query, segments, source_time, 120
            )
            status = "no_match"

            if score >= 0.35:
                status = "candidate_within_120s"

            else:
                # Mở rộng tìm kiếm tới +/-300 giây.
                evidence, score = find_evidence(
                    query, segments, source_time, 300
                )

                if score >= 0.35:
                    status = "candidate_within_300s"
                elif score >= 0.20:
                    status = "weak_match"
                else:
                    status = "no_match"

            evidence_time = (
                evidence["time"] if evidence else ""
            )

            delta = (
                abs(evidence_time - source_time)
                if evidence else ""
            )

            rows.append({
                "case_id": case_id,
                "source": source,
                "video_id": video_id,
                "field": field,
                "source_timestamp": source_time,
                "evidence_timestamp": evidence_time,
                "delta_seconds": delta,
                "score": round(score, 3),
                "status": status,
                "transcript_file": path.name,
                "evidence_text": (
                    evidence["text"] if evidence else ""
                )
            })

    # Lưu toàn bộ kết quả đối chiếu.
    fields = list(rows[0].keys())

    def save_csv(name, data):
        with (OUT / name).open(
            "w", encoding="utf-8-sig", newline=""
        ) as f:
            writer = csv.DictWriter(
                f, fieldnames=fields
            )
            writer.writeheader()
            writer.writerows(data)

    save_csv("evidence_matching_v2.csv", rows)

    # Những trường hợp cần người review.
    review_statuses = {
        "candidate_within_300s",
        "weak_match",
        "no_match",
        "missing_source_timestamp",
        "transcript_missing_or_ambiguous"
    }

    review = [
        r for r in rows
        if r["status"] in review_statuses
    ]

    save_csv("evidence_review_queue_v2.csv", review)

    # Báo cáo chênh lệch timestamp.
    mismatch = [
        r for r in rows
        if isinstance(r["delta_seconds"], int)
        and r["delta_seconds"] > 120
    ]

    save_csv("timestamp_analysis_v2.csv", mismatch)

    # In thống kê.
    counts = Counter(r["status"] for r in rows)

    print("\n===== DXA-FT EVIDENCE V2 =====")
    print("Knowledge cases:", len(cases))
    print("Evidence checks:", len(rows))
    print("Transcripts indexed:", len(cache))

    for status, count in sorted(counts.items()):
        print(f"{status}: {count}")

    print("Review queue:", len(review))
    print("Timestamp differences >120s:", len(mismatch))
    print("\nOutput:", OUT)

if __name__ == "__main__":
    main()
