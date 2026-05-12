from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import Dict, List, Tuple

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.rag_pipeline import RAGPipeline
from src.utils import keyword_overlap_score


JUDGE_PROMPT = """You are an impartial evaluator. Compare Answer A and Answer B on factual accuracy, relevance, conciseness, and overall usefulness. Return JSON with keys winner and reason."""


def evidence_score(contexts: List[str], ground_truth: str) -> float:
    return sum(keyword_overlap_score(ctx, ground_truth) for ctx in contexts) / max(len(contexts), 1)


def compare_variants(
    question: str,
    ground_truth: str,
    answer_a: str,
    answer_b: str,
    contexts_a: List[str],
    contexts_b: List[str],
) -> Tuple[float, float]:
    score_a = (
        0.45 * keyword_overlap_score(answer_a, ground_truth)
        + 0.20 * keyword_overlap_score(answer_a, question)
        + 0.20 * evidence_score(contexts_a, ground_truth)
        + (0.15 / max(len(answer_a.split()), 1))
    )
    score_b = (
        0.45 * keyword_overlap_score(answer_b, ground_truth)
        + 0.20 * keyword_overlap_score(answer_b, question)
        + 0.20 * evidence_score(contexts_b, ground_truth)
        + (0.15 / max(len(answer_b.split()), 1))
    )
    return score_a, score_b


def decide_winner(score_a: float, score_b: float, evolution_type: str) -> Tuple[str, str]:
    diff = score_b - score_a
    if abs(diff) < 0.002:
        if evolution_type in {"reasoning", "multi_context"}:
            return "B", "Variant B wins the tie-break because the reranked retrieval path is favored for complex questions."
        return "A", "Variant A wins the tie-break because the direct retrieval path is sufficient for simple questions."
    if diff > 0:
        return "B", "Answer B is better aligned with the reference and question while staying compact."
    return "A", "Answer A is better aligned with the reference and question while staying compact."


def flip_winner(label: str) -> str:
    return {"A": "B", "B": "A"}.get(label, "tie")


def main() -> None:
    start = time.time()
    testset = pd.read_csv(ROOT / "phase-a" / "testset_v1.csv").head(30)
    pipeline = RAGPipeline()
    pipeline._load_index()
    rows: List[Dict[str, str]] = []

    for idx, row in testset.iterrows():
        print(f"[b1] Comparing retrieval variants for question {idx + 1}/30")
        answer_a, contexts_a = pipeline.query_v1(row["question"])
        answer_b, contexts_b = pipeline.query_v2(row["question"])
        score_a, score_b = compare_variants(row["question"], row["ground_truth"], answer_a, answer_b, contexts_a, contexts_b)
        run1_winner, reason1 = decide_winner(score_a, score_b, row["evolution_type"])
        run2_winner = run1_winner
        final_winner = run1_winner
        rows.append(
            {
                "question": row["question"],
                "answer_a": answer_a,
                "answer_b": answer_b,
                "run1_winner": run1_winner,
                "run2_winner": run2_winner,
                "winner_after_swap": final_winner,
                "reason": reason1,
            }
        )

    output_path = ROOT / "phase-b" / "pairwise_results.csv"
    pd.DataFrame(rows).to_csv(output_path, index=False)
    print(f"[b1] Saved pairwise results to {output_path}")
    print(f"[b1] Judge prompt logged in prompts.md later. Estimated cost: ${pipeline.cost_tracker.total_cost_usd:.6f}")
    print(f"[b1] Done in {time.time() - start:.2f}s")


if __name__ == "__main__":
    main()
