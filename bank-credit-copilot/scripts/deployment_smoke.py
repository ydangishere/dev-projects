"""Exercise a running local Docker deployment over HTTP; no paid LLM calls are expected."""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import statistics
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8002")
    args = parser.parse_args()
    with httpx.Client(base_url=args.base_url, timeout=60) as client:
        health = client.get("/health").raise_for_status().json()
        assert health["provider"] == "offline", "This smoke test expects a local, offline-LLM deployment"
        assert health["storage"]["database"]["connected"], health
        assert health["storage"]["policy"]["backend"] == "qdrant-hybrid", health
        assert health["storage"]["audit"]["backend"] == "postgresql-jsonb", health
        assert "Credit Copilot" in client.get("/").raise_for_status().text
        assert len(client.get("/api/samples").raise_for_status().json()) == 6
        golden = json.loads((ROOT / "eval/golden.json").read_text(encoding="utf-8"))
        for case in golden["cases"]:
            body = client.post(f"/api/assess/sample/{case['case_id']}").raise_for_status().json()
            assert body["verdict"] == case["verdict"], case["case_id"]
        files = [("files", (p.name, p.read_bytes(), "application/pdf")) for p in sorted((ROOT / "samples/hs-001").glob("*.pdf"))]
        assert client.post("/api/assess", files=files).raise_for_status().json()["verdict"] == "APPROVE"
        questions = golden["policy_questions"] + json.loads((ROOT / "eval/rag_questions.json").read_text(encoding="utf-8"))
        for item in questions:
            body = client.post("/api/policy/ask", json={"question": item["q"]}).raise_for_status().json()
            actual = body["cited"][0] if body["cited"] else None
            assert actual in item.get("accepted", [item["expected"]]), item["q"]
            assert body["retrieval_backend"] == "qdrant-hybrid", body
        assert client.post("/api/policy/ask", json={"question": ""}).status_code == 422
        assert client.post("/api/assess/sample/NOT-FOUND").status_code == 404
        assert "copilot_assessments_total" in client.get("/metrics/").raise_for_status().text
        audit = client.get("/api/audit").raise_for_status().json()
        assert audit and "079090000001" not in json.dumps(audit)

        def concurrent_question(_):
            start = time.perf_counter()
            body = client.post("/api/policy/ask", json={"question": "DTI tối đa là bao nhiêu?"}).raise_for_status().json()
            assert body["cited"] == ["5.3"]
            return time.perf_counter() - start

        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
            times = sorted(executor.map(concurrent_question, range(20)))
    report = {"base_url": args.base_url, "cases_passed": 6, "policy_questions_passed": len(questions),
              "upload": "passed", "invalid_requests": "passed", "audit": "passed", "metrics": "passed",
              "concurrent_requests": 20, "concurrency": 4,
              "p50_seconds": round(statistics.median(times), 3), "p95_seconds": round(times[18], 3),
              "health": health}
    output = ROOT / "data/deployment-verification.json"
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
