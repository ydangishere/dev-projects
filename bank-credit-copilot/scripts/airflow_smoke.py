"""Trigger the real Airflow scheduler, wait for success, and save a local verification report."""

from __future__ import annotations

import json
import subprocess
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DAG_ID = "credit_loan_ingestion"


def airflow(*args: str):
    result = subprocess.run(
        ["docker", "compose", "exec", "-T", "airflow", "airflow", *args],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=30, check=True,
    )
    # Airflow may print informational log lines before its JSON result.
    for line in reversed(result.stdout.splitlines()):
        if line.lstrip().startswith(("[", "{")):
            try:
                return json.loads(line)
            except json.JSONDecodeError:
                continue
    raise RuntimeError("Airflow CLI did not return a JSON result")


def main() -> None:
    errors = airflow("dags", "list-import-errors", "--output", "json")
    if errors:
        raise RuntimeError("Airflow has DAG import errors; inspect dags list-import-errors")
    run_id = "verify__" + uuid.uuid4().hex
    airflow("dags", "trigger", "--run-id", run_id, "--output", "json", DAG_ID)
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        runs = airflow("dags", "list-runs", DAG_ID, "--output", "json")
        run = next((item for item in runs if item["run_id"] == run_id), None)
        if run and run["state"] == "failed":
            raise RuntimeError(f"Airflow DAG failed: {run_id}")
        if run and run["state"] == "success":
            tasks = airflow("tasks", "states-for-dag-run", DAG_ID, run_id, "--output", "json")
            if len(tasks) != 2 or any(task["state"] != "success" for task in tasks):
                raise RuntimeError("Not all ingestion tasks succeeded")
            code = """
import json, os, sys
from app.ingestion import IngestionStore
store = IngestionStore(os.environ['DATABASE_URL'])
quality = store.quality_report(os.getenv('INGESTION_SOURCE_NAME', 'sample-loans'), sys.argv[1])
print(json.dumps(quality, default=str))
"""
            result = subprocess.run(
                ["docker", "compose", "exec", "-T", "airflow", "python", "-", run_id],
                input=code, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=30, check=True,
            )
            quality = json.loads(result.stdout)
            if not quality or not quality["report"]["passed"]:
                raise RuntimeError("Airflow run has no passing Great Expectations report")
            report = {"dag": run, "tasks": tasks, "import_errors": errors, "quality": quality}
            destination = ROOT / "data" / "airflow-verification.json"
            destination.parent.mkdir(exist_ok=True)
            destination.write_text(json.dumps(report, indent=2), encoding="utf-8")
            print(json.dumps(report, indent=2))
            return
        time.sleep(3)
    raise TimeoutError(f"Airflow run did not finish within 180 seconds: {run_id}")


if __name__ == "__main__":
    main()
