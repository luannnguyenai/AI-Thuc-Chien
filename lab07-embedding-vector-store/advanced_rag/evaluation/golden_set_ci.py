"""
Module 6: evaluation/golden_set_ci.py
======================================
CI smoke test — verifies the RAG pipeline against a curated golden set.

Golden-set format (golden_set.json):
    [
      {
        "query": "Hồ sơ đăng ký khai sinh gồm những gì?",
        "expected_keywords": ["tờ khai", "giấy chứng sinh"],
        "must_cite": "1.014065"
      },
      …
    ]

Exit codes:
    0 — all items pass
    1 — at least one item fails (blocks CI)

Usage:
    python -m advanced_rag.evaluation.golden_set_ci \\
        --golden evaluation/golden_set.json
"""

from __future__ import annotations

import argparse
import json
import sys
import logging
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _run_pipeline(query: str) -> dict[str, Any]:
    """
    Run the full RAG pipeline programmatically (in-process).

    Returns a dict with keys: answer, citations, abstained, retrieved_docs.

    We import pipeline components lazily so that the import itself does not
    fail if optional dependencies are missing when running unit tests.
    """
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
            "citations": [],
            "abstained": True,
            "retrieved_docs": 0,
        }

    xml_ctx = builder.build(result.parents)
    gen_resp = generator.generate(xml_ctx, query, abstained=result.abstained)
    return {
        "answer": gen_resp.answer,
        "citations": gen_resp.citations,
        "abstained": gen_resp.abstained,
        "retrieved_docs": len(result.parents),
    }


def _check_item(item: dict[str, Any]) -> tuple[bool, list[str]]:
    """
    Run pipeline for one golden-set item and check pass/fail criteria.

    Checks:
    1. Answer is not empty.
    2. All expected_keywords appear in answer (case-insensitive).
    3. must_cite code appears in citations list.

    Returns (passed: bool, failure_reasons: list[str]).
    """
    query: str = item["query"]
    expected_keywords: list[str] = item.get("expected_keywords", [])
    must_cite: str = item.get("must_cite", "")

    logger.info("Running query: %s", query[:80])
    resp = _run_pipeline(query)
    answer = resp.get("answer", "")
    citations = resp.get("citations", [])

    failures: list[str] = []

    # Check 1 — non-empty answer
    if not answer.strip():
        failures.append("Answer is empty.")

    # Check 2 — keyword presence (case-insensitive)
    lower_answer = answer.lower()
    for kw in expected_keywords:
        if kw.lower() not in lower_answer:
            failures.append(f"Missing keyword: '{kw}'")

    # Check 3 — citation
    if must_cite and must_cite not in citations:
        failures.append(f"Expected citation '{must_cite}' not found in {citations}.")

    return (len(failures) == 0), failures


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main(golden_path: str) -> None:
    path = Path(golden_path)
    if not path.exists():
        logger.error("Golden set file not found: %s", golden_path)
        sys.exit(1)

    with open(path, encoding="utf-8") as f:
        golden_set: list[dict[str, Any]] = json.load(f)

    total = len(golden_set)
    passed = 0
    failed = 0

    print(f"\n{'='*60}")
    print(f"  CI Smoke Test — {total} item(s)")
    print(f"{'='*60}\n")

    for i, item in enumerate(golden_set, start=1):
        ok, reasons = _check_item(item)
        status = "✅ PASS" if ok else "❌ FAIL"
        print(f"[{i:02d}/{total}] {status}  |  {item['query'][:60]}")
        if not ok:
            for reason in reasons:
                print(f"         └─ {reason}")
            failed += 1
        else:
            passed += 1

    print(f"\n{'='*60}")
    print(f"  Results: {passed}/{total} passed, {failed}/{total} failed")
    print(f"{'='*60}\n")

    if failed > 0:
        sys.exit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="CI smoke test for the Advanced RAG pipeline.")
    parser.add_argument(
        "--golden",
        default="advanced_rag/evaluation/golden_set.json",
        help="Path to golden_set.json",
    )
    args = parser.parse_args()
    main(args.golden)
