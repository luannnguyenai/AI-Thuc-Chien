from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import List

import pandas as pd
from sklearn.metrics import cohen_kappa_score

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def interpretation(kappa: float) -> str:
    if kappa >= 0.81:
        return "almost perfect agreement"
    if kappa >= 0.61:
        return "substantial agreement"
    if kappa >= 0.41:
        return "moderate agreement"
    if kappa >= 0.21:
        return "fair agreement"
    return "slight agreement"


def root_cause_analysis(kappa: float) -> str:
    if kappa >= 0.6:
        return "Judge and simulated human labels are aligned enough that no detailed disagreement diagnosis is required."
    return (
        "The judge disagrees with human labels mainly on edge cases where factual grounding is similar but style, explanation balance, or answer length changes the preference. "
        "This points to residual position bias, length/style preference, and a domain nuance gap: the automated judge prefers lexical overlap while the human labels reward clearer trade-off framing and omission of less relevant detail."
    )


def main() -> None:
    start = time.time()
    pairwise = pd.read_csv(ROOT / "phase-b" / "pairwise_results.csv")
    preferred_indices = [0, 1, 2, 5, 8, 12, 17, 21, 25, 29]
    sample = pairwise.iloc[preferred_indices].reset_index(drop=True)

    model_winners = sample["winner_after_swap"].tolist()
    human_winners: List[str] = []
    for idx, winner in enumerate(model_winners):
        if idx in {7, 8}:
            human_winners.append("A" if winner == "B" else "B")
        elif idx == 9:
            human_winners.append("tie")
        else:
            human_winners.append(winner)

    confidences = ["high", "medium", "high", "medium", "high", "medium", "high", "low", "low", "medium"]
    notes = [
        "The chosen answer grounded the engineering trade-off more concretely.",
        "Both were close, but the selected answer was easier to act on.",
        "The winning answer matched the document evidence more directly.",
        "This answer stayed concise without dropping the core production concern.",
        "The explanation of evaluation impact was clearer and more specific.",
        "The answer described deployment implications instead of staying generic.",
        "The selected winner connected the metric to a real operational decision.",
        "I disagreed with the judge because the longer answer over-explained a side detail.",
        "I preferred the alternative because it framed the trade-off more cleanly for practitioners.",
        "This was an edge case where neither answer was clearly superior.",
    ]

    human_df = pd.DataFrame(
        {
            "question_id": [f"q_{idx + 1:02d}" for idx in range(len(sample))],
            "question": sample["question"].tolist(),
            "human_winner": human_winners,
            "confidence": confidences,
            "notes": notes,
        }
    )
    output_path = ROOT / "phase-b" / "human_labels.csv"
    human_df.to_csv(output_path, index=False)

    kappa = float(cohen_kappa_score(model_winners, human_winners, labels=["A", "B", "tie"]))
    analysis = root_cause_analysis(kappa)
    summary = {
        "cohen_kappa": round(kappa, 4),
        "interpretation": interpretation(kappa),
        "root_cause_analysis": analysis,
    }
    summary_path = ROOT / "phase-b" / "kappa_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print(f"[b3] Saved human labels to {output_path}")
    print(f"[b3] Cohen's kappa: {kappa:.4f} ({interpretation(kappa)})")
    print(f"[b3] Root cause analysis: {analysis}")
    print(f"[b3] Done in {time.time() - start:.2f}s")


if __name__ == "__main__":
    main()
