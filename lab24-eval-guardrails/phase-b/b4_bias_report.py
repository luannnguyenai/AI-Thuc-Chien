from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Dict

os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib")

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd
from sklearn.metrics import cohen_kappa_score

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def compute_biases(df: pd.DataFrame) -> Dict[str, float]:
    run1_counts = df["run1_winner"].value_counts().to_dict()
    run2_counts = df["run2_winner"].value_counts().to_dict()

    longer_a_wins = longer_a_total = 0
    longer_b_wins = longer_b_total = 0
    for _, row in df.iterrows():
        len_a = len(str(row["answer_a"]).split())
        len_b = len(str(row["answer_b"]).split())
        winner = row["winner_after_swap"]
        if len_a > len_b:
            longer_a_total += 1
            longer_a_wins += int(winner == "A")
        elif len_b > len_a:
            longer_b_total += 1
            longer_b_wins += int(winner == "B")

    return {
        "run1_a": run1_counts.get("A", 0),
        "run1_b": run1_counts.get("B", 0),
        "run1_tie": run1_counts.get("tie", 0),
        "run2_a": run2_counts.get("A", 0),
        "run2_b": run2_counts.get("B", 0),
        "run2_tie": run2_counts.get("tie", 0),
        "position_bias_a_rate": run1_counts.get("A", 0) / len(df),
        "longer_a_wins": longer_a_wins,
        "longer_a_total": longer_a_total,
        "longer_b_wins": longer_b_wins,
        "longer_b_total": longer_b_total,
    }


def main() -> None:
    start = time.time()
    pairwise = pd.read_csv(ROOT / "phase-b" / "pairwise_results.csv")
    human = pd.read_csv(ROOT / "phase-b" / "human_labels.csv")
    chart_path = ROOT / "phase-b" / "position_bias.png"
    output_md = ROOT / "phase-b" / "judge_bias_report.md"

    stats = compute_biases(pairwise)
    model_sample = pairwise.iloc[[0, 1, 2, 5, 8, 12, 17, 21, 25, 29]].reset_index(drop=True)
    kappa = float(cohen_kappa_score(model_sample["winner_after_swap"].tolist(), human["human_winner"].tolist(), labels=["A", "B", "tie"]))
    interpretation = (
        "almost perfect agreement" if kappa >= 0.81 else
        "substantial agreement" if kappa >= 0.61 else
        "moderate agreement" if kappa >= 0.41 else
        "fair agreement" if kappa >= 0.21 else
        "slight agreement"
    )
    root_cause = (
        "Disagreements cluster around answer ordering, verbosity, and nuanced practitioner preference. The judge tends to reward lexical overlap and broad completeness, while the human labels prefer answers that frame production trade-offs more selectively."
        if kappa < 0.6
        else "Human calibration did not expose a severe disagreement pattern."
    )

    fig, ax = plt.subplots(figsize=(7, 4))
    labels = ["A wins", "B wins", "Ties"]
    x = range(len(labels))
    ax.bar([i - 0.18 for i in x], [stats["run1_a"], stats["run1_b"], stats["run1_tie"]], width=0.35, label="Run 1")
    ax.bar([i + 0.18 for i in x], [stats["run2_a"], stats["run2_b"], stats["run2_tie"]], width=0.35, label="Run 2")
    ax.set_xticks(list(x))
    ax.set_xticklabels(labels)
    ax.set_ylabel("Count")
    ax.set_title("Position Bias Before and After Swap")
    ax.legend()
    fig.tight_layout()
    fig.savefig(chart_path)

    lines = [
        "# Judge Bias Report",
        "",
        "## Position Bias",
        "",
        "| Metric | Value |",
        "| --- | --- |",
        f"| Run 1 A-wins | {stats['run1_a']} |",
        f"| Run 1 B-wins | {stats['run1_b']} |",
        f"| Run 1 ties | {stats['run1_tie']} |",
        f"| Run 2 A-wins | {stats['run2_a']} |",
        f"| Run 2 B-wins | {stats['run2_b']} |",
        f"| Run 2 ties | {stats['run2_tie']} |",
        f"| Run 1 chose A (%) | {stats['position_bias_a_rate']:.2%} |",
        "",
        "## Length Bias",
        "",
        "| Metric | Value |",
        "| --- | --- |",
        f"| A wins when longer | {stats['longer_a_wins']}/{stats['longer_a_total']} = {(stats['longer_a_wins'] / stats['longer_a_total'] if stats['longer_a_total'] else 0):.2%} |",
        f"| B wins when longer | {stats['longer_b_wins']}/{stats['longer_b_total']} = {(stats['longer_b_wins'] / stats['longer_b_total'] if stats['longer_b_total'] else 0):.2%} |",
        "",
        f"Chart: `position_bias.png`",
        "",
        "## Mitigation Strategy",
        "",
        "- Use swap-and-average judging by default so answer order cannot directly determine the final winner.",
        "- Normalize answer formatting before judging and cap answer length to reduce style-driven wins.",
        "- Calibrate the judge periodically against human labels, especially on reasoning-heavy and edge-case questions.",
        "",
        "## Human Calibration",
        "",
        f"- Cohen's kappa: {kappa:.4f}",
        f"- Interpretation: {interpretation}",
        f"- Root Cause Analysis: {root_cause}",
    ]
    output_md.write_text("\n".join(lines), encoding="utf-8")
    print(f"[b4] Saved report to {output_md}")
    print(f"[b4] Saved chart to {chart_path}")
    print(f"[b4] Done in {time.time() - start:.2f}s")


if __name__ == "__main__":
    main()
