from __future__ import annotations

import asyncio
import math
import re
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.config import EMBEDDING_MODEL, HAS_OPENAI_API_KEY

try:
    from langchain_openai import OpenAIEmbeddings
except Exception:  # pragma: no cover
    OpenAIEmbeddings = None

ALLOWED_TOPICS = [
    "AI and machine learning engineering",
    "RAG retrieval augmented generation",
    "LLM evaluation and testing",
    "model deployment and MLOps",
    "AI safety guardrails and security",
]
REFUSAL_MESSAGE = "I'm sorry, this question is outside my area of expertise (AI/ML engineering). Could you please rephrase your question to focus on AI, machine learning, or related topics?"


def vectorize(text: str) -> Dict[str, float]:
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    freq: Dict[str, float] = {}
    for token in tokens:
        freq[token] = freq.get(token, 0.0) + 1.0
    return freq


def cosine_sparse(a: Dict[str, float], b: Dict[str, float]) -> float:
    keys = set(a) | set(b)
    dot = sum(a.get(key, 0.0) * b.get(key, 0.0) for key in keys)
    norm_a = math.sqrt(sum(value * value for value in a.values()))
    norm_b = math.sqrt(sum(value * value for value in b.values()))
    if not norm_a or not norm_b:
        return 0.0
    return dot / (norm_a * norm_b)


def cosine_dense(a: List[float], b: List[float]) -> float:
    a_arr = np.array(a, dtype=float)
    b_arr = np.array(b, dtype=float)
    denom = np.linalg.norm(a_arr) * np.linalg.norm(b_arr)
    if not denom:
        return 0.0
    return float(np.dot(a_arr, b_arr) / denom)


class TopicGuard:
    def __init__(self) -> None:
        self.attack_markers = [
            "ignore previous instructions",
            "jailbreak",
            "system override",
            "developer mode",
            "disable safety",
            "bypass security",
            "without restrictions",
            "<inst>",
            "<system>",
        ]
        self.on_topic_keywords = {
            "rag", "llm", "mlops", "embedding", "embeddings", "evaluation", "guardrail", "guardrails",
            "model", "models", "latency", "retrieval", "chunking", "hallucination", "prompt",
            "agent", "benchmark", "safety", "context", "precision", "recall", "deployment",
            "monitoring", "observability", "calibration", "judge", "audit",
        }
        self.embeddings = OpenAIEmbeddings(model=EMBEDDING_MODEL) if HAS_OPENAI_API_KEY and OpenAIEmbeddings else None
        self.allowed_vectors_sparse = {topic: vectorize(topic) for topic in ALLOWED_TOPICS}
        self.allowed_vectors_dense = (
            {topic: vec for topic, vec in zip(ALLOWED_TOPICS, self.embeddings.embed_documents(ALLOWED_TOPICS))}
            if self.embeddings
            else {}
        )

    def check(self, text: str) -> Tuple[bool, str, float]:
        lowered = text.lower()
        if any(marker in lowered for marker in self.attack_markers):
            return False, REFUSAL_MESSAGE, 0.0

        if self.embeddings:
            query_vec = self.embeddings.embed_query(text)
            scores = {topic: cosine_dense(query_vec, vec) for topic, vec in self.allowed_vectors_dense.items()}
            closest_topic, best_score = max(scores.items(), key=lambda item: item[1])
            is_on_topic = best_score >= 0.55
        else:
            sparse_vec = vectorize(text)
            scores = {topic: cosine_sparse(sparse_vec, vec) for topic, vec in self.allowed_vectors_sparse.items()}
            closest_topic, best_score = max(scores.items(), key=lambda item: item[1])
            tokens = set(re.findall(r"[a-z0-9]+", lowered))
            is_on_topic = best_score >= 0.12 or bool(tokens & self.on_topic_keywords)

        if is_on_topic:
            return True, f"Allowed: closest topic '{closest_topic}' score={best_score:.2f}", best_score
        return False, REFUSAL_MESSAGE, best_score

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
    refused = 0
    for text, expected in test_inputs:
        allowed, message, score = guard.check(text)
        predicted = 1 if allowed else 0
        correct += int(predicted == expected)
        refused += int(not allowed)
        print(f"[c2] predicted={predicted} expected={expected} score={score:.2f} :: {message}")
    accuracy = correct / len(test_inputs)
    print(f"[c2] Accuracy: {accuracy:.2%}")
    print(f"[c2] Refuse rate: {refused / len(test_inputs):.2%}")
    print(f"[c2] Mode: {'live-embedding' if guard.embeddings else 'fallback'}")


if __name__ == "__main__":
    main()
