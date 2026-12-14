from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


WORKFLOW_YAML = """name: RAG Eval Gate

on:
  pull_request:
    branches:
      - main

jobs:
  eval:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.10"
      - name: Install dependencies
        run: |
          python -m pip install --upgrade pip
          pip install -r requirements.txt
      - name: Run quick eval gate
        env:
          OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}
        run: |
          python scripts/run_eval.py --threshold faithfulness=0.85 --threshold answer_relevancy=0.80 --threshold context_precision=0.70 --threshold context_recall=0.75
      - name: Upload eval artifact
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: ragas-results
          path: phase-a/ragas_results.csv
"""


RUN_EVAL_PY = """from __future__ import annotations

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
"""


def main() -> None:
    start = time.time()
    workflow_path = ROOT / ".github" / "workflows" / "eval-gate.yml"
    runner_path = ROOT / "scripts" / "run_eval.py"
    workflow_path.write_text(WORKFLOW_YAML, encoding="utf-8")
    runner_path.write_text(RUN_EVAL_PY, encoding="utf-8")
    print(f"[a4] Wrote {workflow_path}")
    print(f"[a4] Wrote {runner_path}")
    print("[a4] Estimated cost: $0.000000")
    print(f"[a4] Done in {time.time() - start:.2f}s")


if __name__ == "__main__":
    main()
