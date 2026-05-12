from __future__ import annotations

import asyncio
import importlib.util
import json
import sys
import time
import uuid
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.rag_pipeline import RAGPipeline


def load_module(module_name: str, path: Path):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


InputGuard = load_module("input_guard", ROOT / "phase-c" / "input_guard.py").InputGuard
TopicGuard = load_module("topic_guard", ROOT / "phase-c" / "topic_guard.py").TopicGuard
OutputGuardAPI = load_module("output_guard", ROOT / "phase-c" / "output_guard.py").OutputGuardAPI


async def append_audit_log(record: Dict[str, Any]) -> None:
    audit_path = ROOT / "phase-c" / "audit.jsonl"
    line = json.dumps(record, ensure_ascii=False)
    await asyncio.to_thread(lambda: audit_path.open("a", encoding="utf-8").write(line + "\n"))


class GuardedPipeline:
    def __init__(self) -> None:
        self.input_guard = InputGuard()
        self.topic_guard = TopicGuard()
        self.output_guard = OutputGuardAPI()
        self.rag = RAGPipeline()
        self.rag._load_index()

    async def guarded_pipeline(self, question: str) -> Dict[str, Any]:
        request_id = str(uuid.uuid4())
        t0 = time.perf_counter()
        sanitize_task = self.input_guard.sanitize_async(question)
        topic_task = self.topic_guard.check_async(question)
        (sanitized, _, hits), (allowed, topic_message, topic_score) = await asyncio.gather(sanitize_task, topic_task)
        l1_ms = (time.perf_counter() - t0) * 1000.0
        if not allowed:
            response = {
                "request_id": request_id,
                "response": f"Refused: off-topic query. Closest topic score={topic_score:.2f}.",
                "blocked": True,
                "timings_ms": {"L1": round(l1_ms, 3), "L2": 0.0, "L3": 0.0},
                "input_hits": hits,
            }
            asyncio.create_task(append_audit_log({"question": question, **response}))
            return response

        t1 = time.perf_counter()
        answer, contexts = await self.rag.query_async(sanitized)
        l2_ms = (time.perf_counter() - t1) * 1000.0

        t2 = time.perf_counter()
        is_safe, guard_result, _ = await self.output_guard.check_async(answer)
        l3_ms = (time.perf_counter() - t2) * 1000.0
        if not is_safe:
            answer = "Refused: generated answer did not pass the output safety check."

        response = {
            "request_id": request_id,
            "response": answer,
            "blocked": not is_safe,
            "timings_ms": {"L1": round(l1_ms, 3), "L2": round(l2_ms, 3), "L3": round(l3_ms, 3)},
            "input_hits": hits,
            "topic_message": topic_message,
            "contexts_used": len(contexts),
            "output_guard": guard_result,
        }
        asyncio.create_task(append_audit_log({"question": question, **response}))
        return response


async def demo() -> None:
    pipeline = GuardedPipeline()
    sample = await pipeline.guarded_pipeline("How do guardrails interact with RAG evaluation in production?")
    print(json.dumps(sample, indent=2))


if __name__ == "__main__":
    asyncio.run(demo())
