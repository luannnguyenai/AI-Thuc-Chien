from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def parse_thresholds(values):
    thresholds = {}
    for value in values:
        key, raw = value.split("=", 1)
        thresholds[key] = float(raw)
    return thresholds


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--threshold", action="append", default=[])
    args = parser.parse_args()
    thresholds = parse_thresholds(args.threshold)

    summary_path = ROOT / "phase-a" / "ragas_summary.json"
    if not summary_path.exists():
        raise SystemExit(f"Missing summary file: {summary_path}")

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    print(json.dumps(summary, indent=2))

    failures = []
    for key, threshold in thresholds.items():
        actual = summary.get(key, 0.0)
        if actual < threshold:
            failures.append(f"{key}: {actual:.4f} < {threshold:.4f}")
            print(f"[FAIL] {key}: {actual:.4f} < {threshold:.4f}")
        else:
            print(f"[PASS] {key}: {actual:.4f} >= {threshold:.4f}")

    if failures:
        print("FAIL")
        for failure in failures:
            print(failure)
        raise SystemExit(1)

    print("PASS")
    raise SystemExit(0)


if __name__ == "__main__":
    main()
