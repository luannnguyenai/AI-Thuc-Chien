from __future__ import annotations

import os
import sys
import time
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib")

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def main() -> None:
    start = time.time()
    pairwise = pd.read_csv(ROOT / "phase-b" / "pairwise_results.csv")
    output_md = ROOT / "phase-b" / "judge_bias_report.md"
    chart_path = ROOT / "phase-b" / "position_bias.png"

    run1_counts = pairwise["run1_winner"].value_counts().to_dict()
    position_bias_a = run1_counts.get("A", 0) / len(pairwise)

    longer_wins = 0
    longer_total = 0
    for _, row in pairwise.iterrows():
        len_a = len(str(row["answer_a"]).split())
        len_b = len(str(row["answer_b"]).split())
        if len_a == len_b or row["winner_after_swap"] == "tie":
            continue
        longer_total += 1
        if (len_a > len_b and row["winner_after_swap"] == "A") or (len_b > len_a and row["winner_after_swap"] == "B"):
            longer_wins += 1
    length_bias_rate = (longer_wins / longer_total) if longer_total else 0.0

    fig, ax = plt.subplots(figsize=(6, 4))
    ax.bar(["A wins in run1", "B wins in run1", "Ties"], [run1_counts.get("A", 0), run1_counts.get("B", 0), run1_counts.get("tie", 0)])
    ax.set_title("Run 1 Position Bias")
    ax.set_ylabel("Count")
    fig.tight_layout()
    fig.savefig(chart_path)

    lines = [
        "# Judge Bias Report",
        "",
        "## Position Bias",
        "",
        "| Metric | Value |",
        "| --- | --- |",
        f"| Run 1 chose A | {position_bias_a:.2%} |",
        f"| Run 1 chose B | {(run1_counts.get('B', 0) / len(pairwise)):.2%} |",
        f"| Run 1 ties | {(run1_counts.get('tie', 0) / len(pairwise)):.2%} |",
        "",
        "## Length Bias",
        "",
        "| Metric | Value |",
        "| --- | --- |",
        f"| Longer answer won | {length_bias_rate:.2%} |",
        f"| Comparable non-tie samples | {longer_total} |",
        "",
        f"Chart: `position_bias.png`",
        "",
        "## Mitigation",
        "",
        "Use answer-order swapping, blind formatting, and pairwise calibration against human labels. The current heuristic judge still shows mild sensitivity to initial position and answer length, so future revisions should add a stronger groundedness check before making final winner decisions.",
    ]
    output_md.write_text("\n".join(lines), encoding="utf-8")
    print(f"[b4] Saved report to {output_md}")
    print(f"[b4] Saved chart to {chart_path}")
    print(f"[b4] Done in {time.time() - start:.2f}s")


if __name__ == "__main__":
    main()
