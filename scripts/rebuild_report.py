"""Rebuild the report files of a benchmark run that stopped before its end.

speechlab.evaluation.benchmark appends every finished row to rows.jsonl and every failure to
failures.jsonl. When a run is stopped (time limit, lost terminal), this script writes the same
per_recording.csv, aggregate.csv and report.md from those rows, adds a failure entry that says
the run is partial, and leaves a PARTIAL marker. It never invents the rows that did not run.

Usage: python -m scripts.rebuild_report results/<run_id> [--config configs/smoke.yaml]
"""

import argparse
import json
from pathlib import Path

from speechlab.config import load_config
from speechlab.evaluation.reports import make_report


def read_records(path):
    path = Path(path)
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def rebuild(run, config):
    run = Path(run)
    if (run / "aggregate.csv").exists() and not (run / "PARTIAL").exists():
        raise SystemExit(f"{run} already has a complete report; nothing to rebuild")
    rows = read_records(run / "rows.jsonl")
    failures = read_records(run / "failures.jsonl")
    if not rows and not failures:
        raise SystemExit(f"{run} has no saved rows")
    note = "Run stopped before completion; report rebuilt from the rows saved until then"
    failures.append({"error": note, "partial": True, "rows": len(rows)})
    (run / "PARTIAL").write_text(note + "\n", encoding="utf-8")
    make_report(run, rows, failures, config)
    return len(rows), len(failures) - 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--config", default="configs/smoke.yaml")
    args = parser.parse_args()
    rows, failures = rebuild(args.run, load_config(args.config))
    print(f"{args.run}: report rebuilt from {rows} rows and {failures} recorded failures (partial)")


if __name__ == "__main__":
    main()
