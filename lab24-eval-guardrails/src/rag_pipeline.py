from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import re
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

CURRENT_FILE = Path(__file__).resolve()
PROJECT_SRC_ROOT = CURRENT_FILE.parents[1]
if str(PROJECT_SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_SRC_ROOT))

try:
    from openai import OpenAI
except Exception:  # pragma: no cover
    OpenAI = None

try:
    from langchain_openai import ChatOpenAI
except Exception:  # pragma: no cover
    ChatOpenAI = None

from src.config import (
    CHROMA_DIR,
    CHUNK_OVERLAP,
    CHUNK_SIZE,
    DEFAULT_RANDOM_STATE,
    EMBEDDING_MODEL,
    HAS_OPENAI_API_KEY,
    INDEX_METADATA_FILE,
    MAX_CONCURRENT,
    MODEL_NAME,
    OPENAI_API_KEY,
    OPENAI_PRICING,
    PAIRWISE_BASE_TOP_K,
    PROJECT_ROOT,
    REQUEST_TIMEOUT,
    TOP_K,
)
from src.utils import CostTracker, ensure_dir, estimate_tokens, keyword_overlap_score, retry_with_backoff


class RAGPipeline:
    def __init__(self, random_state: int = DEFAULT_RANDOM_STATE) -> None:
        self.random_state = random_state
        self.project_root = PROJECT_ROOT
        self.vector_dir = ensure_dir(Path(CHROMA_DIR))
        self.index_path = self.vector_dir / "local_index.json"
        self.cost_tracker = CostTracker()
        self.semaphore = asyncio.Semaphore(MAX_CONCURRENT)
        self.client = OpenAI(api_key=OPENAI_API_KEY) if OpenAI and HAS_OPENAI_API_KEY else None
        self.langchain_chat = (
            ChatOpenAI(model=MODEL_NAME, max_retries=3, timeout=REQUEST_TIMEOUT, temperature=0.2)
            if ChatOpenAI and HAS_OPENAI_API_KEY
            else None
        )
        self._index: List[Dict[str, Any]] = []

    def _split_text(self, text: str) -> List[str]:
        text = re.sub(r"\n{3,}", "\n\n", text)
        chunks: List[str] = []
        start = 0
        while start < len(text):
            end = min(len(text), start + CHUNK_SIZE)
            chunks.append(text[start:end].strip())
            start = end - CHUNK_OVERLAP
            if start < 0:
                start = 0
            if end == len(text):
                break
        return [chunk for chunk in chunks if chunk]

    def _hash_embedding(self, text: str, dim: int = 256) -> List[float]:
        vector = np.zeros(dim, dtype=float)
        for token in re.findall(r"[a-z0-9_]+", text.lower()):
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            for i in range(0, min(len(digest), dim), 2):
                idx = digest[i] % dim
                sign = 1.0 if digest[i + 1] % 2 == 0 else -1.0
                vector[idx] += sign
        norm = np.linalg.norm(vector)
        return (vector / norm).tolist() if norm else vector.tolist()

    @retry_with_backoff
    def _embed_texts(self, texts: Sequence[str]) -> List[List[float]]:
        if self.client:
            response = self.client.embeddings.create(model=EMBEDDING_MODEL, input=list(texts))
            token_cost = sum(estimate_tokens(text) for text in texts) / 1000.0
            self.cost_tracker.add(
                "embedding",
                token_cost * OPENAI_PRICING["text-embedding-3-small_per_1k"],
                {"count": len(texts)},
            )
            return [item.embedding for item in response.data]
        return [self._hash_embedding(text) for text in texts]

    def _cosine(self, a: Sequence[float], b: Sequence[float]) -> float:
        a_arr = np.array(a, dtype=float)
        b_arr = np.array(b, dtype=float)
        denom = np.linalg.norm(a_arr) * np.linalg.norm(b_arr)
        if not denom:
            return 0.0
        return float(np.dot(a_arr, b_arr) / denom)

    def _persist_index(self) -> None:
        self.index_path.write_text(json.dumps(self._index, indent=2), encoding="utf-8")
        INDEX_METADATA_FILE.write_text(
            json.dumps(
                {
                    "num_chunks": len(self._index),
                    "embedding_model": EMBEDDING_MODEL,
                    "generator_model": MODEL_NAME,
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    def _load_index(self) -> None:
        if self.index_path.exists():
            self._index = json.loads(self.index_path.read_text(encoding="utf-8"))

    def load_and_index(self, docs_dir: str) -> Dict[str, Any]:
        docs_path = Path(docs_dir)
        print(f"[rag] Loading docs from {docs_path} ...")
        md_files = sorted(docs_path.glob("*.md"))
        if not md_files:
            raise FileNotFoundError(f"No markdown files found in {docs_path}")

        records: List[Dict[str, Any]] = []
        for md_file in md_files:
            text = md_file.read_text(encoding="utf-8")
            for chunk_id, chunk in enumerate(self._split_text(text)):
                records.append(
                    {
                        "doc_name": md_file.name,
                        "chunk_id": chunk_id,
                        "text": chunk,
                    }
                )
        print(f"[rag] Chunked {len(md_files)} docs into {len(records)} chunks.")
        embeddings = self._embed_texts([record["text"] for record in records])
        for record, embedding in zip(records, embeddings):
            record["embedding"] = embedding
        self._index = records
        self._persist_index()
        print(f"[rag] Index persisted to {self.index_path}.")
        print(f"[rag] Estimated cumulative cost: ${self.cost_tracker.total_cost_usd:.6f}")
        return {
            "num_docs": len(md_files),
            "num_chunks": len(records),
            "cost_usd": round(self.cost_tracker.total_cost_usd, 8),
        }

    def _ensure_index(self) -> None:
        if not self._index:
            self._load_index()
        if not self._index:
            raise RuntimeError("Index not loaded. Run load_and_index() first.")

    def _retrieve(self, question: str, top_k: int = TOP_K) -> List[Dict[str, Any]]:
        self._ensure_index()
        question_embedding = self._embed_texts([question])[0]
        scored = []
        for record in self._index:
            scored.append((self._cosine(question_embedding, record["embedding"]), record))
        scored.sort(key=lambda item: item[0], reverse=True)
        return [
            {
                **record,
                "score": round(score, 6),
            }
            for score, record in scored[:top_k]
        ]

    def retrieve(self, question: str, top_k: int = TOP_K) -> List[Dict[str, Any]]:
        return self._retrieve(question, top_k=top_k)

    def _rerank_keyword(self, question: str, contexts: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        reranked = []
        for rank, ctx in enumerate(contexts):
            overlap = keyword_overlap_score(question, ctx["text"])
            final_score = (0.7 * ctx["score"]) + (0.3 * overlap) - (rank * 0.0001)
            reranked.append(({**ctx, "keyword_overlap": round(overlap, 6)}, final_score))
        reranked.sort(key=lambda item: item[1], reverse=True)
        return [item[0] for item in reranked]

    def _fallback_answer(self, question: str, contexts: List[Dict[str, Any]]) -> str:
        keywords = set(re.findall(r"[a-z0-9]+", question.lower()))
        supporting = []
        for ctx in contexts:
            sentences = re.split(r"(?<=[.!?])\s+", ctx["text"].replace("\n", " "))
            for sentence in sentences:
                if keywords & set(re.findall(r"[a-z0-9]+", sentence.lower())):
                    supporting.append(sentence.strip())
            if len(supporting) >= 3:
                break
        if not supporting:
            supporting = [ctx["text"][:220].replace("\n", " ") for ctx in contexts[:2]]
        answer = " ".join(supporting[:3])
        return answer[:700].strip()

    @retry_with_backoff
    def _generate_answer(self, question: str, contexts: List[Dict[str, Any]]) -> str:
        if self.client:
            context_block = "\n\n".join(
                f"[{idx + 1}] {ctx['doc_name']} :: {ctx['text']}" for idx, ctx in enumerate(contexts)
            )
            prompt = (
                "You are an AI/ML engineering assistant. Answer only using the provided context. "
                "If the context is insufficient, say so briefly.\n\n"
                f"Question: {question}\n\nContext:\n{context_block}\n\nAnswer:"
            )
            response = self.client.chat.completions.create(
                model=MODEL_NAME,
                temperature=0.2,
                messages=[
                    {"role": "system", "content": "Answer factually and concisely from the context."},
                    {"role": "user", "content": prompt},
                ],
            )
            usage = getattr(response, "usage", None)
            input_tokens = getattr(usage, "prompt_tokens", estimate_tokens(prompt))
            output_tokens = getattr(usage, "completion_tokens", estimate_tokens(response.choices[0].message.content))
            cost = (
                (input_tokens / 1000.0) * OPENAI_PRICING["gpt-4o-mini_input_per_1k"]
                + (output_tokens / 1000.0) * OPENAI_PRICING["gpt-4o-mini_output_per_1k"]
            )
            self.cost_tracker.add("generation", cost, {"question": question[:80]})
            return response.choices[0].message.content.strip()
        return self._fallback_answer(question, contexts)

    def query_v1(self, question: str, top_k: int = TOP_K) -> Tuple[str, List[str]]:
        contexts = self._retrieve(question, top_k=top_k)
        answer = self._generate_answer(question, contexts)
        return answer, [ctx["text"] for ctx in contexts]

    def query_v2(self, question: str, top_k: int = TOP_K, candidate_k: Optional[int] = None) -> Tuple[str, List[str]]:
        candidate_count = candidate_k if candidate_k is not None else max(top_k + 3, 8)
        contexts = self._retrieve(question, top_k=candidate_count)
        reranked = self._rerank_keyword(question, contexts)[:top_k]
        answer = self._generate_answer(question, reranked)
        return answer, [ctx["text"] for ctx in reranked]

    async def query_async(self, question: str, version: str = "v1", top_k: Optional[int] = None) -> Tuple[str, List[str]]:
        async with self.semaphore:
            if version == "v2":
                return await asyncio.to_thread(self.query_v2, question, top_k or TOP_K)
            return await asyncio.to_thread(self.query_v1, question, top_k or TOP_K)

    def pairwise_answers(self, question: str) -> Tuple[Tuple[str, List[str]], Tuple[str, List[str]]]:
        answer_a = self.query_v1(question, top_k=PAIRWISE_BASE_TOP_K)
        answer_b = self.query_v2(question, top_k=TOP_K, candidate_k=max(TOP_K + 3, 8))
        return answer_a, answer_b


def _main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Build or query the Lab 24 RAG index.")
    parser.add_argument("--docs_dir", default="docs", help="Directory containing markdown docs.")
    parser.add_argument("--question", default="", help="Optional question to query after indexing.")
    args = parser.parse_args(argv)

    pipeline = RAGPipeline()
    started = time.time()
    summary = pipeline.load_and_index(args.docs_dir)
    print(f"[rag] Index summary: {json.dumps(summary, indent=2)}")
    if args.question:
        answer, contexts = pipeline.query_v1(args.question)
        print("[rag] Sample answer:")
        print(answer)
        print(f"[rag] Retrieved {len(contexts)} contexts.")
    print(f"[rag] Total wall time: {time.time() - started:.2f}s")
    print(f"[rag] Total estimated cost: ${pipeline.cost_tracker.total_cost_usd:.6f}")
    return 0


if __name__ == "__main__":
    sys.exit(_main())
