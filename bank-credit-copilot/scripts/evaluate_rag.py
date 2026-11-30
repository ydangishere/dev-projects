"""Evaluate real Qdrant hybrid retrieval and the BM25 fallback without calling an LLM."""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.llm import LLMConfig  # noqa: E402
from app.pipeline import CreditCopilot, Settings  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--qdrant-url", default=os.getenv("QDRANT_URL", "http://127.0.0.1:6333"))
    args = parser.parse_args()
    original = json.loads((ROOT / "eval/golden.json").read_text(encoding="utf-8"))["policy_questions"]
    extra = json.loads((ROOT / "eval/rag_questions.json").read_text(encoding="utf-8"))
    reports = {}
    with tempfile.TemporaryDirectory() as temporary:
        for mode in ("bm25-memory", "qdrant-hybrid"):
            settings = Settings(qdrant_url=args.qdrant_url if mode == "qdrant-hybrid" else "",
                                audit_path=Path(temporary) / "audit.jsonl")
            copilot = CreditCopilot(settings, LLMConfig())
            if copilot.policy.backend != mode:
                raise RuntimeError(f"Requested {mode} but got {copilot.policy.status()}")
            rows = []
            for item in [*original, *extra]:
                start = time.perf_counter()
                result = copilot.ask_policy(item["q"])
                actual = result["cited"][0] if result["cited"] else None
                rows.append({**item, "actual": actual, "passed": actual in item.get("accepted", [item["expected"]]),
                             "seconds": round(time.perf_counter() - start, 3),
                             "top_clauses": [source["clause_id"] for source in result["sources"]]})
            reports[mode] = {"backend": copilot.policy.status(), "total": len(rows),
                             "original_passed": sum(row["passed"] for row in rows[:len(original)]),
                             "passed": sum(row["passed"] for row in rows), "results": rows}
            print(json.dumps({"mode": mode, "total": len(rows), "passed": reports[mode]["passed"],
                              "failures": [row for row in rows if not row["passed"]]}, ensure_ascii=True), flush=True)
    destination = ROOT / "data/rag-evaluation.json"
    destination.parent.mkdir(exist_ok=True)
    destination.write_text(json.dumps(reports, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if all(report["passed"] == report["total"] for report in reports.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
