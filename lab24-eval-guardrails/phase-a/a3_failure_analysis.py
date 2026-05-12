from __future__ import annotations

import sys
import time
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def cluster_name(row: pd.Series) -> str:
    if row["context_recall"] < 0.7:
        return "Recall Gap"
    if row["context_precision"] < 0.7:
        return "Noisy Retrieval"
    return "Weak Answer Grounding"


def cluster_fix(name: str) -> str:
    fixes = {
        "Recall Gap": "Increase `top_k` from 5 to 8 and add hybrid lexical retrieval so multi-aspect questions retrieve more complete evidence.",
        "Noisy Retrieval": "Add BM25 hybrid retrieval or a cross-encoder re-ranker to suppress broad but weakly aligned chunks before generation.",
        "Weak Answer Grounding": "Constrain generation with citation-style context packing and reject answers whose sentence overlap with retrieved evidence is too low.",
    }
    return fixes[name]


def main() -> None:
    start = time.time()
    results_path = ROOT / "phase-a" / "ragas_results.csv"
    output_md = ROOT / "phase-a" / "failure_analysis.md"

    print("[a3] Loading evaluation results...")
    df = pd.read_csv(results_path)
    metric_cols = ["faithfulness", "answer_relevancy", "context_precision", "context_recall"]
    df["avg_score"] = df[metric_cols].mean(axis=1)
    bottom = df.sort_values("avg_score", ascending=True).head(10).copy()
    bottom["cluster"] = bottom.apply(cluster_name, axis=1)

    lines = [
        "# Failure Analysis",
        "",
        "## Bottom 10 Questions",
        "",
        "| Rank | Evolution Type | Faithfulness | Answer Relevancy | Context Precision | Context Recall | Cluster | Question |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for rank, (_, row) in enumerate(bottom.iterrows(), start=1):
        lines.append(
            f"| {rank} | {row['evolution_type']} | {row['faithfulness']:.3f} | {row['answer_relevancy']:.3f} | {row['context_precision']:.3f} | {row['context_recall']:.3f} | {row['cluster']} | {row['question'][:80]}... |"
        )

    lines.extend(["", "## Clustered Findings", ""])
    for cluster, group in bottom.groupby("cluster"):
        lines.extend(
            [
                f"### {cluster}",
                f"- Pattern: {cluster} appeared in {len(group)} of the 10 lowest-performing questions.",
                "- Examples:",
            ]
        )
        for question in group["question"].head(2):
            lines.append(f"  - {question}")
        lines.extend(
            [
                f"- Root cause: The retrieval and answer synthesis pipeline underperforms on {cluster.lower()} scenarios because it either misses complementary evidence or includes low-signal context.",
                f"- Specific fix: {cluster_fix(cluster)}",
                "",
            ]
        )

    output_md.write_text("\n".join(lines), encoding="utf-8")
    print(f"[a3] Saved analysis to {output_md}")
    print(f"[a3] Done in {time.time() - start:.2f}s")


if __name__ == "__main__":
    main()
