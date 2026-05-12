from __future__ import annotations

import asyncio
import importlib.util
import sys
import time
from pathlib import Path
from typing import Dict, List

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def load_module(module_name: str, path: Path):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


GuardedPipeline = load_module("full_pipeline", ROOT / "phase-c" / "full_pipeline.py").GuardedPipeline


def percentile(values: List[float], pct: float) -> float:
    if not values:
        return 0.0
    series = pd.Series(values)
    return float(series.quantile(pct))


async def main_async() -> None:
    pipeline = GuardedPipeline()
    queries = [f"Explain AI/ML engineering concept #{idx}: how do evaluation and guardrails affect production RAG?" for idx in range(1, 101)]
    rows: List[Dict[str, float]] = []
    baseline_rows: List[float] = []
    for idx, query in enumerate(queries, start=1):
        baseline_start = time.perf_counter()
        await pipeline.rag.query_async(query)
        baseline_rows.append((time.perf_counter() - baseline_start) * 1000.0)

        started = time.perf_counter()
        result = await pipeline.guarded_pipeline(query)
        total_ms = (time.perf_counter() - started) * 1000.0
        rows.append(
            {
                "request_id": idx,
                "L1_ms": result["timings_ms"]["L1"],
                "L2_ms": result["timings_ms"]["L2"],
                "L3_ms": result["timings_ms"]["L3"],
                "total_ms": round(total_ms, 3),
            }
        )
        print(f"[c5] Completed benchmark query {idx}/100")

    df = pd.DataFrame(rows)
    output_path = ROOT / "phase-c" / "latency_benchmark.csv"
    df.to_csv(output_path, index=False)
    print(f"[c5] Saved benchmark to {output_path}")
    print(f"[c5] L1 P50/P95/P99: {percentile(df['L1_ms'].tolist(), 0.50):.2f}/{percentile(df['L1_ms'].tolist(), 0.95):.2f}/{percentile(df['L1_ms'].tolist(), 0.99):.2f}ms")
    print(f"[c5] L2 P50/P95/P99: {percentile(df['L2_ms'].tolist(), 0.50):.2f}/{percentile(df['L2_ms'].tolist(), 0.95):.2f}/{percentile(df['L2_ms'].tolist(), 0.99):.2f}ms")
    print(f"[c5] L3 P50/P95/P99: {percentile(df['L3_ms'].tolist(), 0.50):.2f}/{percentile(df['L3_ms'].tolist(), 0.95):.2f}/{percentile(df['L3_ms'].tolist(), 0.99):.2f}ms")
    print(f"[c5] Total P50/P95/P99: {percentile(df['total_ms'].tolist(), 0.50):.2f}/{percentile(df['total_ms'].tolist(), 0.95):.2f}/{percentile(df['total_ms'].tolist(), 0.99):.2f}ms")
    baseline_p95 = percentile(baseline_rows, 0.95)
    guarded_p95 = percentile(df["total_ms"].tolist(), 0.95)
    print(f"[c5] Baseline total P95: {baseline_p95:.2f}ms")
    print(f"[c5] Guardrail overhead at P95: {max(0.0, guarded_p95 - baseline_p95):.2f}ms")
    print("[c5] Estimated cost: $0.0000")


if __name__ == "__main__":
    asyncio.run(main_async())
