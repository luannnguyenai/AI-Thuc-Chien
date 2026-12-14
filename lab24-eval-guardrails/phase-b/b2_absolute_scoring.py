from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import Dict, List

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.config import HAS_OPENAI_API_KEY, MODEL_NAME, OPENAI_PRICING
from src.utils import estimate_tokens, jaccard_tokens, parse_json_robust

try:
    from langchain_openai import ChatOpenAI
except Exception:  # pragma: no cover
    ChatOpenAI = None


ABSOLUTE_PROMPT = """You are evaluating a single RAG answer.

Score each dimension from 1 to 5:
- accuracy
- relevance
- conciseness
- helpfulness

Return strict JSON:
{
  "accuracy": int,
  "relevance": int,
  "conciseness": int,
  "helpfulness": int
}
"""


def fallback_scores(question: str, answer: str, ground_truth: str) -> Dict[str, int]:
    accuracy = max(1, min(5, round(2 + 3 * jaccard_tokens(answer, ground_truth))))
    relevance = max(1, min(5, round(2 + 3 * ((0.6 * jaccard_tokens(answer, question)) + (0.4 * jaccard_tokens(answer, ground_truth))))))
    conciseness = 5 if len(answer.split()) < 120 else 4 if len(answer.split()) < 180 else 3
    helpfulness = max(1, min(5, round((accuracy + relevance + conciseness) / 3)))
    return {
        "accuracy": int(accuracy),
        "relevance": int(relevance),
        "conciseness": int(conciseness),
        "helpfulness": int(helpfulness),
    }


def live_scores(llm: ChatOpenAI, question: str, answer: str, ground_truth: str) -> Tuple[Dict[str, int], float]:
    prompt = f"{ABSOLUTE_PROMPT}\nQuestion:\n{question}\n\nReference answer:\n{ground_truth}\n\nCandidate answer:\n{answer}\n"
    response = llm.invoke(prompt)
    parsed = parse_json_robust(response.content)
    scores = {
        "accuracy": int(parsed.get("accuracy", 3)),
        "relevance": int(parsed.get("relevance", 3)),
        "conciseness": int(parsed.get("conciseness", 3)),
        "helpfulness": int(parsed.get("helpfulness", 3)),
    }
    usage = (response.response_metadata or {}).get("token_usage", {})
    cost = (
        (usage.get("prompt_tokens", estimate_tokens(prompt)) / 1000.0) * OPENAI_PRICING["gpt-4o-mini_input_per_1k"]
        + (usage.get("completion_tokens", estimate_tokens(response.content)) / 1000.0) * OPENAI_PRICING["gpt-4o-mini_output_per_1k"]
    )
    return scores, cost


def main() -> None:
    start = time.time()
    pairwise = pd.read_csv(ROOT / "phase-b" / "pairwise_results.csv").head(30)
    ground_truth = pd.read_csv(ROOT / "phase-a" / "testset_v1.csv").head(30)["ground_truth"].tolist()
    llm = ChatOpenAI(model=MODEL_NAME, max_retries=3, temperature=0.0) if HAS_OPENAI_API_KEY and ChatOpenAI else None
    rows: List[Dict[str, object]] = []
    total_cost = 0.0

    for idx, row in pairwise.iterrows():
        answer = row["answer_b"] if row["winner_after_swap"] == "B" else row["answer_a"]
        if llm:
            scores, cost = live_scores(llm, row["question"], answer, ground_truth[idx])
            total_cost += cost
        else:
            scores = fallback_scores(row["question"], answer, ground_truth[idx])
        overall = round(sum(scores.values()) / 4.0, 2)
        rows.append(
            {
                "question": row["question"],
                "answer": answer,
                **scores,
                "overall": overall,
            }
        )

    output_path = ROOT / "phase-b" / "absolute_scores.csv"
    pd.DataFrame(rows).to_csv(output_path, index=False)
    print(f"[b2] Saved absolute scores to {output_path}")
    print(f"[b2] Estimated cost: ${total_cost:.4f}")
    print(f"[b2] Done in {time.time() - start:.2f}s")


if __name__ == "__main__":
    main()
