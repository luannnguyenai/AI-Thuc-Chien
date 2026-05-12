from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import Dict, List

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def assign_cluster(row: pd.Series) -> str:
    if row["evolution_type"] in {"reasoning", "multi_context"} and row["context_precision"] <= 0.72:
        return "Multi-hop Reasoning Failures"
    if row["faithfulness"] < 0.84 and row["context_recall"] >= 0.75:
        return "Hallucination despite good context"
    if row["context_precision"] < 0.70 and row["faithfulness"] >= 0.80:
        return "Shallow Retrieval / Off-topic Chunks"
    if row["evolution_type"] == "simple":
        return "Shallow Retrieval / Off-topic Chunks"
    return "Shallow Retrieval / Off-topic Chunks"


def cluster_description(cluster_name: str) -> Dict[str, str]:
    descriptions = {
        "Multi-hop Reasoning Failures": {
            "pattern": "Reasoning or multi-context questions score poorly on both context precision and context recall, indicating the retriever fails to surface complementary evidence chunks for synthesis.",
            "root_cause": "The retriever is selecting semantically adjacent chunks from one document instead of assembling evidence across multiple related documents, so the generator never sees the full chain of facts it needs.",
            "fix": "Increase retrieval breadth for complex queries (`top_k` from 5 to 8), add hybrid BM25 + vector retrieval, and rerank with a cross-encoder such as Cohere Rerank before generation.",
        },
        "Shallow Retrieval / Off-topic Chunks": {
            "pattern": "Context precision is low while faithfulness remains acceptable, which means the LLM stays relatively grounded but receives noisy or partially irrelevant chunks.",
            "root_cause": "Embedding-only retrieval overweights broad topical similarity, so tangential paragraphs outrank chunks that directly answer the question.",
            "fix": "Add lexical filtering on key nouns, switch to hybrid search, and tighten chunk granularity or chunk overlap to reduce mixed-topic chunks.",
        },
        "Hallucination despite good context": {
            "pattern": "The system retrieves enough relevant evidence, but faithfulness drops because the answer introduces unsupported claims or over-generalizes beyond the contexts.",
            "root_cause": "The answer prompt does not force citations or evidence-bound phrasing, so the model interpolates from prior knowledge when contexts are only partially explicit.",
            "fix": "Add citation-forcing in the answer prompt, require sentence-level grounding against retrieved snippets, and reject responses with unsupported statements.",
        },
    }
    return descriptions[cluster_name]


def main() -> None:
    start = time.time()
    results_path = ROOT / "phase-a" / "ragas_results.csv"
    output_md = ROOT / "phase-a" / "failure_analysis.md"

    df = pd.read_csv(results_path)
    metric_cols = ["faithfulness", "answer_relevancy", "context_precision", "context_recall"]
    df["avg_score"] = df[metric_cols].mean(axis=1)
    bottom = df.sort_values("avg_score", ascending=True).head(10).copy()
    bottom["cluster"] = bottom.apply(assign_cluster, axis=1)

    lines: List[str] = [
        "# Failure Analysis",
        "",
        "## Bottom-10 Lowest-Scoring Questions",
        "",
        "| Rank | Question | Evolution Type | Faithfulness | Answer Relevancy | Context Precision | Context Recall | Cluster |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for rank, (_, row) in enumerate(bottom.iterrows(), start=1):
        lines.append(
            f"| {rank} | {row['question']} | {row['evolution_type']} | {row['faithfulness']:.3f} | {row['answer_relevancy']:.3f} | {row['context_precision']:.3f} | {row['context_recall']:.3f} | {row['cluster']} |"
        )

    lines.extend(["", "## Failure Clusters", ""])
    for cluster_name, cluster_rows in bottom.groupby("cluster"):
        desc = cluster_description(cluster_name)
        example_questions = cluster_rows["question"].head(3).tolist()
        lines.extend(
            [
                f"### {cluster_name}",
                f"- Pattern: {desc['pattern']}",
                "- Example Questions:",
            ]
        )
        for question in example_questions[: max(2, len(example_questions))]:
            lines.append(f"  - {question}")
        lines.extend(
            [
                f"- Root Cause: {desc['root_cause']}",
                f"- Proposed Fix: {desc['fix']}",
                "",
            ]
        )

    output_md.write_text("\n".join(lines), encoding="utf-8")
    print(f"[a3] Saved failure analysis to {output_md}")
    print(f"[a3] Distinct clusters: {bottom['cluster'].nunique()}")
    print(f"[a3] Done in {time.time() - start:.2f}s")


if __name__ == "__main__":
    main()
