from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import pandas as pd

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

    subprocess.run([sys.executable, str(ROOT / "phase-a" / "a2_run_ragas.py")], check=True)
    df = pd.read_csv(ROOT / "phase-a" / "ragas_results.csv").head(10)
    summary = {
        "faithfulness": float(df["faithfulness"].mean()),
        "answer_relevancy": float(df["answer_relevancy"].mean()),
        "context_precision": float(df["context_precision"].mean()),
        "context_recall": float(df["context_recall"].mean()),
    }
    print(json.dumps(summary, indent=2))

    failures = []
    for key, threshold in thresholds.items():
        actual = summary.get(key, 0.0)
        if actual < threshold:
            failures.append(f"{key}: {actual:.4f} < {threshold:.4f}")

    if failures:
        print("FAIL")
        for failure in failures:
            print(failure)
        raise SystemExit(1)

    print("PASS")
    raise SystemExit(0)


if __name__ == "__main__":
    main()
