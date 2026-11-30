"""Validate source files with Great Expectations without writing loan records."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.data_quality import validate_batch  # noqa: E402
from app.ingestion import read_source  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, default=ROOT / "samples")
    parser.add_argument("--output", type=Path, default=ROOT / "data" / "quality-preview.json")
    args = parser.parse_args()
    cases, fingerprint = read_source(args.source_dir)
    report = {"source_sha256": fingerprint, **validate_batch(cases)}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "checks"}, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
