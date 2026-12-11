import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CURATED = ROOT / "data" / "curated"

SOURCE = CURATED / "C07.json"
OUTPUT = CURATED / "curated_cases.jsonl"

REQUIRED = [
    "case_id",
    "video_id",
    "question",
    "answer",
    "evidence_timestamp",
    "verification_status",
    "source_type",
]

def main():
    if not SOURCE.exists():
        raise FileNotFoundError(f"Missing: {SOURCE}")

    case = json.loads(SOURCE.read_text(encoding="utf-8-sig"))

    missing = [
        field for field in REQUIRED
        if field not in case or case[field] is None
    ]

    if missing:
        raise ValueError(f"Missing fields: {missing}")

    if case["verification_status"] != "verified":
        raise ValueError("Unverified case cannot enter dataset")

    if not case["question"].strip() or not case["answer"].strip():
        raise ValueError("Question or answer is empty")

    if not isinstance(case["evidence_timestamp"], int):
        raise ValueError("Timestamp must be an integer")

    CURATED.mkdir(parents=True, exist_ok=True)

    OUTPUT.write_text(
        json.dumps(case, ensure_ascii=False) + "\n",
        encoding="utf-8"
    )

    # Đọc lại để xác nhận JSONL hợp lệ.
    records = [
        json.loads(line)
        for line in OUTPUT.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    print("DATASET BUILDER: PASS")
    print("Records:", len(records))
    print("Verified:", sum(
        x["verification_status"] == "verified"
        for x in records
    ))
    print("Output:", OUTPUT)

if __name__ == "__main__":
    main()
