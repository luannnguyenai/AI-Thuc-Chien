from __future__ import annotations

import asyncio
import json
import random
import re
import time
from dataclasses import dataclass, field
from functools import wraps
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip().lower())


def parse_json_robust(text: str) -> Dict[str, Any]:
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?", "", cleaned, flags=re.IGNORECASE).strip()
    cleaned = re.sub(r"```$", "", cleaned).strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                pass
    return {}


def safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def estimate_tokens(text: str) -> int:
    return max(1, int(len(text) / 4))


def retry_with_backoff(
    func: Optional[Callable[..., Any]] = None,
    *,
    max_retries: int = 3,
    base_delay: float = 1.0,
    factor: float = 2.0,
    jitter: float = 0.25,
) -> Callable[..., Any]:
    def decorator(inner: Callable[..., Any]) -> Callable[..., Any]:
        if asyncio.iscoroutinefunction(inner):

            @wraps(inner)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                delay = base_delay
                for attempt in range(1, max_retries + 1):
                    try:
                        return await inner(*args, **kwargs)
                    except Exception:
                        if attempt == max_retries:
                            raise
                        await asyncio.sleep(delay + random.random() * jitter)
                        delay *= factor

            return async_wrapper

        @wraps(inner)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            delay = base_delay
            for attempt in range(1, max_retries + 1):
                try:
                    return inner(*args, **kwargs)
                except Exception:
                    if attempt == max_retries:
                        raise
                    time.sleep(delay + random.random() * jitter)
                    delay *= factor

        return sync_wrapper

    if func is not None:
        return decorator(func)
    return decorator


@dataclass
class CostTracker:
    total_cost_usd: float = 0.0
    events: List[Dict[str, Any]] = field(default_factory=list)

    def add(self, operation: str, cost_usd: float, metadata: Optional[Dict[str, Any]] = None) -> None:
        self.total_cost_usd += float(cost_usd)
        self.events.append(
            {
                "operation": operation,
                "cost_usd": round(float(cost_usd), 8),
                "metadata": metadata or {},
            }
        )

    def summary(self) -> Dict[str, Any]:
        return {
            "total_cost_usd": round(self.total_cost_usd, 8),
            "num_events": len(self.events),
            "events": self.events,
        }


def keyword_overlap_score(text_a: str, text_b: str) -> float:
    tokenize = lambda value: set(re.findall(r"[a-z0-9]+", value.lower()))
    a_tokens = tokenize(text_a)
    b_tokens = tokenize(text_b)
    if not a_tokens or not b_tokens:
        return 0.0
    return len(a_tokens & b_tokens) / len(a_tokens | b_tokens)


def jaccard_tokens(text_a: str, text_b: str) -> float:
    return keyword_overlap_score(text_a, text_b)


def chunk_list(items: Iterable[Any], size: int) -> List[List[Any]]:
    batch: List[Any] = []
    batches: List[List[Any]] = []
    for item in items:
        batch.append(item)
        if len(batch) == size:
            batches.append(batch)
            batch = []
    if batch:
        batches.append(batch)
    return batches
