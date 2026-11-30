"""Run the same ingestion as Airflow manually, without installing Airflow on Windows."""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.envfile import load_env_file  # noqa: E402
from app.ingestion import run_ingestion  # noqa: E402


def main() -> None:
    load_env_file(ROOT / ".env")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, default=ROOT / "samples")
    parser.add_argument("--source-name", default="sample-loans")
    parser.add_argument("--run-id", default="manual__" + datetime.now(UTC).isoformat())
    args = parser.parse_args()
    summary = run_ingestion(args.source_dir, os.getenv("DATABASE_URL", ""), args.run_id, args.source_name)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
