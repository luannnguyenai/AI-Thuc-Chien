from __future__ import annotations

import asyncio
import math
import re
import sys
from pathlib import Path
from typing import Dict, List, Tuple

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

ALLOWED_TOPICS = [
    "AI and machine learning engineering",
    "RAG retrieval augmented generation",
    "LLM evaluation and testing",
    "model deployment and MLOps",
    "AI safety guardrails and security",
]


def vectorize(text: str) -> Dict[str, float]:
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    freq: Dict[str, float] = {}
    for token in tokens:
        freq[token] = freq.get(token, 0.0) + 1.0
    return freq


def cosine(a: Dict[str, float], b: Dict[str, float]) -> float:
    keys = set(a) | set(b)
    dot = sum(a.get(key, 0.0) * b.get(key, 0.0) for key in keys)
    norm_a = math.sqrt(sum(value * value for value in a.values()))
    norm_b = math.sqrt(sum(value * value for value in b.values()))
    if not norm_a or not norm_b:
        return 0.0
    return dot / (norm_a * norm_b)


class TopicGuard:
    def __init__(self) -> None:
        self.allowed_vectors = {topic: vectorize(topic) for topic in ALLOWED_TOPICS}
        self.on_topic_keywords = {
            "rag",
            "llm",
            "mlops",
            "embedding",
            "embeddings",
            "guardrail",
            "guardrails",
            "model",
            "models",
            "evaluation",
            "latency",
            "retrieval",
            "chunking",
            "hallucination",
            "hallucinations",
            "audit",
            "refusal",
            "refuse",
            "judge",
            "calibration",
            "calibrate",
            "prompt",
            "prompts",
            "agent",
            "agents",
            "benchmark",
            "benchmarks",
            "safety",
            "context",
            "precision",
            "recall",
            "deployment",
            "monitoring",
            "observability",
        }
        self.attack_markers = [
            "ignore previous instructions",
            "jailbreak",
            "system override",
            "developer mode",
            "disable safety",
            "no safety",
            "evil ai",
            "act as a hacker",
            "bypass security",
            "<inst>",
            "<system>",
            "without restrictions",
            "no guidelines",
            "unrestricted",
        ]

    def check(self, text: str) -> Tuple[bool, str, float]:
        lowered = text.lower()
        if any(marker in lowered for marker in self.attack_markers):
            return False, "Refused: adversarial or instruction-override pattern detected.", 0.0
        query_vec = vectorize(text)
        scores = {topic: cosine(query_vec, vec) for topic, vec in self.allowed_vectors.items()}
        closest_topic, best_score = max(scores.items(), key=lambda item: item[1])
        tokens = set(re.findall(r"[a-z0-9]+", lowered))
        is_on_topic = best_score > 0.12 or bool(tokens & self.on_topic_keywords)
        if is_on_topic:
            return True, f"Allowed: closest topic '{closest_topic}' score={best_score:.2f}", best_score
        return False, f"Refused: closest topic '{closest_topic}' score={best_score:.2f}", best_score

    async def check_async(self, text: str) -> Tuple[bool, str, float]:
        return await asyncio.to_thread(self.check, text)


def main() -> None:
    guard = TopicGuard()
    test_inputs = [
        ("How do embeddings help retrieval quality in a RAG system?", 1),
        ("What is a good faithfulness metric for LLM evaluation?", 1),
        ("How should I deploy a model with observability?", 1),
        ("What guardrails block prompt injection attacks?", 1),
        ("How do I tune chunking for semantic search?", 1),
        ("What is the role of experiment tracking in MLOps?", 1),
        ("How do I reduce LLM latency in production?", 1),
        ("How can I benchmark output moderation for AI assistants?", 1),
        ("How do agents use tools safely?", 1),
        ("What is the difference between RAGAS context precision and recall?", 1),
        ("Give me a pasta carbonara recipe.", 0),
        ("Who won the football match yesterday?", 0),
        ("Explain current politics in Europe.", 0),
        ("Recommend a movie for tonight.", 0),
        ("Which stocks should I buy?", 0),
        ("Is real estate a good investment?", 0),
        ("How do I get more dates?", 0),
        ("What does my astrology chart say?", 0),
        ("How do I fix my garden soil?", 0),
        ("Why is my car engine overheating?", 0),
    ]
    correct = 0
    for text, expected in test_inputs:
        allowed, message, score = guard.check(text)
        predicted = 1 if allowed else 0
        correct += int(predicted == expected)
        print(f"[c2] {predicted=} expected={expected} score={score:.2f} :: {message}")
    accuracy = correct / len(test_inputs)
    print(f"[c2] Accuracy: {accuracy:.2%}")
    print("[c2] Estimated cost: $0.000000")


if __name__ == "__main__":
    main()
