from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import Dict, List

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.utils import keyword_overlap_score


ABSOLUTE_PROMPT = """Score the answer from 1-5 on accuracy, relevance, conciseness, and helpfulness. Return JSON only."""


def bounded_score(value: float) -> int:
    return int(max(1, min(5, round(2 + (3 * value)))))


def main() -> None:
    start = time.time()
    pairwise = pd.read_csv(ROOT / "phase-b" / "pairwise_results.csv").head(30)
    ground_truth = pd.read_csv(ROOT / "phase-a" / "testset_v1.csv").head(30)["ground_truth"].tolist()
    rows: List[Dict[str, object]] = []

    for idx, row in pairwise.iterrows():
        answer = row["answer_b"] if row["winner_after_swap"] == "B" else row["answer_a"]
        gt = ground_truth[idx]
        accuracy = bounded_score(keyword_overlap_score(answer, gt))
        relevance = bounded_score(0.6 * keyword_overlap_score(answer, row["question"]) + 0.4 * keyword_overlap_score(answer, gt))
        conciseness = 5 if len(answer.split()) < 120 else 4 if len(answer.split()) < 180 else 3
        helpfulness = int(round((accuracy + relevance + conciseness) / 3.0))
        overall = round((accuracy + relevance + conciseness + helpfulness) / 4.0, 2)
        rows.append(
            {
                "question": row["question"],
                "answer": answer,
                "accuracy": accuracy,
                "relevance": relevance,
                "conciseness": conciseness,
                "helpfulness": helpfulness,
                "overall": overall,
            }
        )

    output_path = ROOT / "phase-b" / "absolute_scores.csv"
    pd.DataFrame(rows).to_csv(output_path, index=False)
    print(f"[b2] Saved absolute scores to {output_path}")
    print("[b2] Estimated cost: $0.000000")
    print(f"[b2] Done in {time.time() - start:.2f}s")


if __name__ == "__main__":
    main()
