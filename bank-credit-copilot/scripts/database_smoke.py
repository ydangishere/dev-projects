"""Smoke-test PostgreSQL + pgvector without calling an LLM."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.llm import LLMConfig  # noqa: E402
from app.pipeline import CreditCopilot, Settings  # noqa: E402


def main() -> int:
    settings = Settings.from_env()
    if not settings.database_url:
        raise SystemExit("Set DATABASE_URL before running the database smoke test")
    copilot = CreditCopilot(settings, LLMConfig())
    status = copilot.storage_status()
    assert status["database"]["connected"], status
    assert status["policy"]["backend"] == "postgresql+pgvector", status
    assert status["audit"]["backend"] == "postgresql-jsonb", status

    answer = copilot.ask_policy("DTI tối đa là bao nhiêu?")
    assert answer["cited"] == ["5.3"], answer
    assessment = copilot.assess_sample("HS-001")
    assert assessment["verdict"] == "APPROVE", assessment["verdict"]
    latest = copilot.audit.tail(5)
    assert any(item.get("case_id") == "HS-001" for item in latest), latest

    # A new application instance must reuse the stored policy and audit records.
    reloaded = CreditCopilot(settings, LLMConfig())
    reloaded_status = reloaded.storage_status()
    assert reloaded_status["policy"]["backend"] == "postgresql+pgvector", reloaded_status
    assert reloaded_status["database"]["policy_clauses"] == len(copilot.policy.clauses), reloaded_status
    assert any(item["audit_id"] == latest[0]["audit_id"] for item in reloaded.audit.tail(5))

    print(json.dumps({"storage": copilot.storage_status(), "policy_answer": answer["answer"],
                      "assessment": assessment["verdict"], "audit_rows_read": len(latest),
                      "reload_persistence": "passed"},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
