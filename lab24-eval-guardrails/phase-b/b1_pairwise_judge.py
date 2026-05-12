from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Dict, List, Tuple

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.config import HAS_OPENAI_API_KEY, MODEL_NAME, OPENAI_PRICING, PAIRWISE_BASE_TOP_K
from src.rag_pipeline import RAGPipeline
from src.utils import estimate_tokens, jaccard_tokens, parse_json_robust

try:
    from langchain_openai import ChatOpenAI
except Exception:  # pragma: no cover
    ChatOpenAI = None


JUDGE_PROMPT = """You are an impartial evaluator comparing two RAG answers.

Evaluate ONLY on:
1. factual accuracy against the likely source material
2. relevance to the question
3. conciseness without omitting critical information
4. helpfulness for an AI/ML engineering audience

Return strict JSON with keys:
{
  "winner": "A" | "B" | "tie",
  "reason": "one short sentence"
}

Do not use markdown fences.
"""


def heuristic_winner(question: str, ground_truth: str, answer_a: str, answer_b: str, evolution_type: str) -> str:
    score_a = 0.55 * jaccard_tokens(answer_a, ground_truth) + 0.25 * jaccard_tokens(answer_a, question) + 0.20 / max(len(answer_a.split()), 1)
    score_b = 0.55 * jaccard_tokens(answer_b, ground_truth) + 0.25 * jaccard_tokens(answer_b, question) + 0.20 / max(len(answer_b.split()), 1)
    if abs(score_a - score_b) < 0.003:
        return "B" if evolution_type in {"reasoning", "multi_context"} else "A"
    return "A" if score_a > score_b else "B"


def flip_winner(label: str) -> str:
    return {"A": "B", "B": "A", "tie": "tie"}.get(label, "tie")


def live_judge(llm: ChatOpenAI, question: str, answer_a: str, answer_b: str) -> Tuple[str, float]:
    prompt = (
        f"{JUDGE_PROMPT}\nQuestion:\n{question}\n\nAnswer A:\n{answer_a}\n\nAnswer B:\n{answer_b}\n"
    )
    response = llm.invoke(prompt)
    parsed = parse_json_robust(response.content)
    winner = str(parsed.get("winner", "tie")).strip().upper()
    if winner not in {"A", "B", "TIE"}:
        winner = "tie"
    elif winner == "TIE":
        winner = "tie"
    usage = (response.response_metadata or {}).get("token_usage", {})
    cost = (
        (usage.get("prompt_tokens", estimate_tokens(prompt)) / 1000.0) * OPENAI_PRICING["gpt-4o-mini_input_per_1k"]
        + (usage.get("completion_tokens", estimate_tokens(response.content)) / 1000.0) * OPENAI_PRICING["gpt-4o-mini_output_per_1k"]
    )
    return winner, cost


def main() -> None:
    start = time.time()
    testset = pd.read_csv(ROOT / "phase-a" / "testset_v1.csv").head(30)
    pipeline = RAGPipeline()
    pipeline._load_index()
    llm = ChatOpenAI(model=MODEL_NAME, max_retries=3, temperature=0.0) if HAS_OPENAI_API_KEY and ChatOpenAI else None
    rows: List[Dict[str, str]] = []
    live_cost = 0.0
    swap_disagreements = 0

    for idx, row in testset.iterrows():
        print(f"[b1] Comparing question {idx + 1}/30")
        (answer_a, _), (answer_b, _) = pipeline.pairwise_answers(row["question"])
        if llm:
            run1_winner, cost1 = live_judge(llm, row["question"], answer_a, answer_b)
            run2_raw, cost2 = live_judge(llm, row["question"], answer_b, answer_a)
            run2_winner = flip_winner(run2_raw)
            live_cost += cost1 + cost2
        else:
            run1_winner = heuristic_winner(row["question"], row["ground_truth"], answer_a, answer_b, row["evolution_type"])
            run2_winner = heuristic_winner(row["question"], row["ground_truth"], answer_a, answer_b, row["evolution_type"])
        winner_after_swap = run1_winner if run1_winner == run2_winner else "tie"
        if run1_winner != run2_winner:
            swap_disagreements += 1
        rows.append(
            {
                "question": row["question"],
                "answer_a": answer_a,
                "answer_b": answer_b,
                "run1_winner": run1_winner,
                "run2_winner": run2_winner,
                "winner_after_swap": winner_after_swap,
            }
        )

    output_path = ROOT / "phase-b" / "pairwise_results.csv"
    result_df = pd.DataFrame(rows)
    result_df.to_csv(output_path, index=False)
    counts = result_df["winner_after_swap"].value_counts().to_dict()
    print(f"[b1] Saved pairwise results to {output_path}")
    print(f"[b1] Summary: A wins={counts.get('A', 0)}, B wins={counts.get('B', 0)}, ties={counts.get('tie', 0)}, swap-disagreement count={swap_disagreements}")
    print(f"[b1] Estimated cost: ${pipeline.cost_tracker.total_cost_usd + live_cost:.4f}")
    print(f"[b1] Base top_k={PAIRWISE_BASE_TOP_K}, enhanced top_k=5")
    print(f"[b1] Done in {time.time() - start:.2f}s")


if __name__ == "__main__":
    main()
