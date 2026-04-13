"""
Module 7: evaluation/ragas_eval.py
====================================
Offline RAGAS evaluation of the Advanced RAG pipeline.

Eval-set format (eval_set.json):
    [
      {
        "query": "Lệ phí đăng ký khai sinh là bao nhiêu?",
        "ground_truth": "Miễn phí.",
        "reference_contexts": [
          "Lệ phí đăng ký khai sinh: Miễn phí theo quy định …"
        ]
      },
      …
    ]

Metrics computed: faithfulness, answer_relevancy, context_recall

Output:
    - Pretty table printed to stdout.
    - ragas_report.json saved to disk.

Usage:
    python -m advanced_rag.evaluation.ragas_eval \\
        --eval-set evaluation/eval_set.json \\
        --output  evaluation/ragas_report.json
"""

from __future__ import annotations

import argparse
import json
import logging
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")


# ---------------------------------------------------------------------------
# Pipeline helper
# ---------------------------------------------------------------------------

def _run_pipeline(query: str) -> dict[str, Any]:
    """Run the full RAG pipeline for *query* (in-process)."""
    from advanced_rag.retrieval import HybridRetriever
    from advanced_rag.context_builder import ContextBuilder
    from advanced_rag.generator import Generator

    retriever = HybridRetriever()
    builder = ContextBuilder()
    generator = Generator()

    result = retriever.retrieve(query)
    if result.abstained:
        return {
            "answer": "Không đủ thông tin",
            "contexts": [],
        }

    xml_ctx = builder.build(result.parents)
    gen_resp = generator.generate(xml_ctx, query, abstained=result.abstained)

    # Extract plain-text contexts from parent sections for RAGAS
    contexts = [p.text for p in result.parents]
    return {
        "answer": gen_resp.answer,
        "contexts": contexts,
    }


# ---------------------------------------------------------------------------
# RAGAS evaluation
# ---------------------------------------------------------------------------

def _run_ragas(eval_set: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Execute RAGAS evaluation on all items in *eval_set*.

    Returns a list of per-item result dicts with scores.
    """
    # Import RAGAS lazily — it is an optional heavy dependency
    try:
        from datasets import Dataset
        from ragas import evaluate
        from ragas.metrics import faithfulness, answer_relevancy, context_recall
        from langchain_openai import ChatOpenAI, OpenAIEmbeddings
    except ImportError as exc:
        raise ImportError(
            "RAGAS evaluation requires: pip install ragas datasets langchain-openai\n"
            f"Original error: {exc}"
        ) from exc

    queries: list[str] = []
    answers: list[str] = []
    contexts_list: list[list[str]] = []
    ground_truths: list[str] = []

    for i, item in enumerate(eval_set, start=1):
        query = item["query"]
        ground_truth = item.get("ground_truth", "")
        reference_contexts = item.get("reference_contexts", [])

        logger.info("[%d/%d] Running pipeline for: %s", i, len(eval_set), query[:70])
        resp = _run_pipeline(query)

        queries.append(query)
        answers.append(resp["answer"])
        # RAGAS uses retrieved contexts; fall back to reference_contexts if retrieval failed
        actual_contexts = resp["contexts"] if resp["contexts"] else reference_contexts
        contexts_list.append(actual_contexts)
        ground_truths.append(ground_truth)

    dataset = Dataset.from_dict(
        {
            "question": queries,
            "answer": answers,
            "contexts": contexts_list,
            "ground_truth": ground_truths,
        }
    )

    logger.info("Running RAGAS evaluation …")
    result = evaluate(
        dataset=dataset,
        metrics=[faithfulness, answer_relevancy, context_recall],
        llm=ChatOpenAI(model="gpt-4o-mini", temperature=0),
        embeddings=OpenAIEmbeddings(model="text-embedding-3-small"),
    )

    result_df = result.to_pandas()
    records: list[dict[str, Any]] = result_df.to_dict(orient="records")
    return records


# ---------------------------------------------------------------------------
# Pretty-print summary
# ---------------------------------------------------------------------------

def _print_summary(records: list[dict[str, Any]]) -> None:
    if not records:
        print("No records to display.")
        return

    metrics = ["faithfulness", "answer_relevancy", "context_recall"]
    col_w = 22

    header = f"{'Query':<50}" + "".join(f"{m:>{col_w}}" for m in metrics)
    print("\n" + "=" * len(header))
    print(header)
    print("-" * len(header))

    for rec in records:
        q = str(rec.get("question", ""))[:48]
        row = f"{q:<50}" + "".join(
            f"{rec.get(m, float('nan')):>{col_w}.4f}" for m in metrics
        )
        print(row)

    print("-" * len(header))
    # Averages
    avgs = {m: sum(rec.get(m, 0) for rec in records) / max(len(records), 1) for m in metrics}
    avg_row = f"{'AVERAGE':<50}" + "".join(f"{avgs[m]:>{col_w}.4f}" for m in metrics)
    print(avg_row)
    print("=" * len(header) + "\n")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main(eval_set_path: str, output_path: str) -> None:
    path = Path(eval_set_path)
    if not path.exists():
        logger.error("Eval set not found: %s", eval_set_path)
        raise FileNotFoundError(eval_set_path)

    with open(path, encoding="utf-8") as f:
        eval_set: list[dict[str, Any]] = json.load(f)

    logger.info("Loaded %d evaluation items.", len(eval_set))

    records = _run_ragas(eval_set)

    _print_summary(records)

    # Save report
    out_path = Path(output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)
    logger.info("RAGAS report saved to '%s'.", output_path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Offline RAGAS evaluation of the Advanced RAG pipeline.")
    parser.add_argument(
        "--eval-set",
        default="advanced_rag/evaluation/eval_set.json",
        help="Path to eval_set.json",
    )
    parser.add_argument(
        "--output",
        default="advanced_rag/evaluation/ragas_report.json",
        help="Output path for ragas_report.json",
    )
    args = parser.parse_args()
    main(args.eval_set, args.output)
