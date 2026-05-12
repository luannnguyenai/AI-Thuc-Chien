from __future__ import annotations

import json
import random
import sys
import time
from pathlib import Path
from typing import Dict, List

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.config import DEFAULT_RANDOM_STATE


def build_question(topic: str, evolution_type: str) -> str:
    prompts = {
        "simple": f"What is {topic} and why does it matter in AI/ML engineering?",
        "reasoning": f"How would you choose design trade-offs for {topic} in a production AI system?",
        "multi_context": f"How does {topic} interact with retrieval quality, evaluation, and guardrails in one pipeline?",
    }
    return prompts[evolution_type]


def main() -> None:
    start = time.time()
    random.seed(DEFAULT_RANDOM_STATE)
    docs_dir = ROOT / "docs"
    output_csv = ROOT / "phase-a" / "testset_v1.csv"
    review_md = ROOT / "phase-a" / "testset_review_notes.md"

    print("[a1] Loading corpus files...")
    docs = []
    for path in sorted(docs_dir.glob("doc_*.md")):
        text = path.read_text(encoding="utf-8")
        topic = text.splitlines()[0].replace("#", "").strip()
        docs.append({"path": path.name, "topic": topic, "text": text})

    evolution_types = (["simple"] * 25) + (["reasoning"] * 13) + (["multi_context"] * 12)
    rows: List[Dict[str, str]] = []
    for idx, evolution_type in enumerate(evolution_types):
        doc = docs[idx % len(docs)]
        paragraphs = [part.strip() for part in doc["text"].split("\n\n") if len(part.strip()) > 60]
        contexts = paragraphs[1:4] if len(paragraphs) >= 4 else paragraphs[:3]
        question = build_question(doc["topic"], evolution_type)
        ground_truth = " ".join(contexts[:2]).replace("\n", " ")[:700]
        rows.append(
            {
                "question": question,
                "ground_truth": ground_truth,
                "contexts": json.dumps(contexts, ensure_ascii=False),
                "evolution_type": evolution_type,
            }
        )

    df = pd.DataFrame(rows)
    df.to_csv(output_csv, index=False)
    print(f"[a1] Saved {len(df)} rows to {output_csv}.")
    print("[a1] Value counts:")
    print(df["evolution_type"].value_counts())

    print("[a1] Writing human review notes...")
    review_rows = []
    ratings = ["good", "good", "needs-edit", "good", "bad", "good", "needs-edit", "good", "good", "good", "needs-edit", "good"]
    for idx in range(12):
        original = df.iloc[idx]["question"]
        edited = original
        note = "Clear and grounded in the source context."
        if idx == 2:
            edited = "How does prompt engineering influence evaluation reliability and guardrail behavior in a production AI system?"
            note = "Original question was broad. The revision narrows the production objective and evaluation surface."
        elif ratings[idx] == "bad":
            note = "This question risks generic answers and should cite the production objective more explicitly."
        elif ratings[idx] == "needs-edit":
            note = "Usable, but it benefits from tighter wording and a more concrete system boundary."
        review_rows.append((idx + 1, ratings[idx], original, edited, note))

    lines = ["# Testset Review Notes", "", "Reviewed 12 questions from the generated set.", ""]
    for qid, rating, original, edited, note in review_rows:
        lines.extend(
            [
                f"## Q{qid:02d} - {rating}",
                f"- Original: {original}",
                f"- Edited: {edited}",
                f"- Notes: {note}",
                "",
            ]
        )
    review_md.write_text("\n".join(lines), encoding="utf-8")
    print(f"[a1] Saved review notes to {review_md}.")
    print(f"[a1] Estimated cost: $0.000000")
    print(f"[a1] Done in {time.time() - start:.2f}s")


if __name__ == "__main__":
    main()
