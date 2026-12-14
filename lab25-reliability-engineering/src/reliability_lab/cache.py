from __future__ import annotations

import hashlib
import re
import time
from dataclasses import dataclass
from typing import Any

PRIVACY_PATTERNS = re.compile(
    r"\b(balance|password|credit.card|ssn|social.security|user.\d+|account.\d+)\b",
    re.IGNORECASE,
)

_STOPWORDS = {
    "a", "an", "the", "for", "of", "to", "in", "on", "at", "is", "are", "and",
    "or", "with", "what", "should", "do", "i", "me", "you", "my", "be", "by",
    "from", "as", "it", "this", "that", "these", "those", "how", "when", "where",
    "why", "who", "which",
}


def _is_uncacheable(query: str) -> bool:
    """Return True if query contains privacy-sensitive keywords."""
    return bool(PRIVACY_PATTERNS.search(query))


def _looks_like_false_hit(query: str, cached_key: str) -> bool:
    """Return True if query and cached key contain different 4-digit numbers (years, IDs)."""
    nums_q = set(re.findall(r"\b\d{4}\b", query))
    nums_c = set(re.findall(r"\b\d{4}\b", cached_key))
    return bool(nums_q and nums_c and nums_q != nums_c)


def _tokens(s: str) -> set[str]:
    raw = re.findall(r"[a-z0-9]+", s.lower())
    return {t for t in raw if t not in _STOPWORDS}


@dataclass(slots=True)
class CacheEntry:
    key: str
    value: str
    created_at: float
    metadata: dict[str, str]


class ResponseCache:
    """In-memory cache with content-aware similarity and safety guardrails."""

    def __init__(self, ttl_seconds: int, similarity_threshold: float):
        self.ttl_seconds = ttl_seconds
        self.similarity_threshold = similarity_threshold
        self._entries: list[CacheEntry] = []
        self.false_hit_log: list[dict[str, object]] = []

    def get(self, query: str) -> tuple[str | None, float]:
        if _is_uncacheable(query):
            return None, 0.0
        now = time.time()
        self._entries = [e for e in self._entries if now - e.created_at <= self.ttl_seconds]

        # Exact-match fast path.
        for entry in self._entries:
            if entry.key.strip().lower() == query.strip().lower():
                return entry.value, 1.0

        best_value: str | None = None
        best_score = 0.0
        best_key: str | None = None
        for entry in self._entries:
            score = self.similarity(query, entry.key)
            if score > best_score:
                best_score = score
                best_value = entry.value
                best_key = entry.key
        if best_value is not None and best_score >= self.similarity_threshold:
            if best_key is not None and _looks_like_false_hit(query, best_key):
                self.false_hit_log.append(
                    {"query": query, "cached_key": best_key, "score": best_score}
                )
                return None, best_score
            return best_value, best_score
        return None, best_score

    def set(self, query: str, value: str, metadata: dict[str, str] | None = None) -> None:
        if _is_uncacheable(query):
            return
        self._entries.append(CacheEntry(query, value, time.time(), metadata or {}))

    @staticmethod
    def similarity(a: str, b: str) -> float:
        """Token-overlap Jaccard with stopword filtering + length penalty.

        Improves on naive token overlap by:
        - ignoring stopwords so common boilerplate doesn't inflate scores
        - applying a length-ratio penalty so very different-length queries score lower
        """
        left = _tokens(a)
        right = _tokens(b)
        if not left or not right:
            return 0.0
        jaccard = len(left & right) / len(left | right)
        length_ratio = min(len(left), len(right)) / max(len(left), len(right))
        return jaccard * length_ratio


class SharedRedisCache:
    """Redis-backed shared cache for multi-instance deployments."""

    def __init__(
        self,
        redis_url: str,
        ttl_seconds: int,
        similarity_threshold: float,
        prefix: str = "rl:cache:",
    ):
        import redis as redis_lib

        self.ttl_seconds = ttl_seconds
        self.similarity_threshold = similarity_threshold
        self.prefix = prefix
        self.false_hit_log: list[dict[str, object]] = []
        self._redis: Any = redis_lib.Redis.from_url(redis_url, decode_responses=True)

    def ping(self) -> bool:
        try:
            return bool(self._redis.ping())
        except Exception:
            return False

    def get(self, query: str) -> tuple[str | None, float]:
        if _is_uncacheable(query):
            return None, 0.0
        try:
            exact_key = f"{self.prefix}{self._query_hash(query)}"
            exact = self._redis.hget(exact_key, "response")
            if exact is not None:
                cached_q = self._redis.hget(exact_key, "query") or query
                if _looks_like_false_hit(query, cached_q):
                    self.false_hit_log.append(
                        {"query": query, "cached_key": cached_q, "score": 1.0}
                    )
                    return None, 1.0
                return exact, 1.0

            best_score = 0.0
            best_value: str | None = None
            best_key_query: str | None = None
            for key in self._redis.scan_iter(f"{self.prefix}*"):
                cached_q = self._redis.hget(key, "query")
                if not cached_q:
                    continue
                score = ResponseCache.similarity(query, cached_q)
                if score > best_score:
                    best_score = score
                    best_value = self._redis.hget(key, "response")
                    best_key_query = cached_q
            if best_value is not None and best_score >= self.similarity_threshold:
                if best_key_query is not None and _looks_like_false_hit(query, best_key_query):
                    self.false_hit_log.append(
                        {"query": query, "cached_key": best_key_query, "score": best_score}
                    )
                    return None, best_score
                return best_value, best_score
            return None, best_score
        except Exception:
            # Graceful degradation if Redis is unreachable mid-call.
            return None, 0.0

    def set(self, query: str, value: str, metadata: dict[str, str] | None = None) -> None:
        if _is_uncacheable(query):
            return
        try:
            key = f"{self.prefix}{self._query_hash(query)}"
            self._redis.hset(key, mapping={"query": query, "response": value})
            self._redis.expire(key, self.ttl_seconds)
        except Exception:
            return

    def flush(self) -> None:
        try:
            for key in self._redis.scan_iter(f"{self.prefix}*"):
                self._redis.delete(key)
        except Exception:
            return

    def close(self) -> None:
        if self._redis is not None:
            self._redis.close()

    @staticmethod
    def _query_hash(query: str) -> str:
        return hashlib.md5(query.lower().strip().encode()).hexdigest()[:12]
