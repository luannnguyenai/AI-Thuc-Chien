"""
Module 2: retrieval.py
======================
Hybrid retrieval with Reciprocal Rank Fusion (RRF), abstention guard,
and hierarchical child-to-parent mapping.

Pipeline
--------
    user query
        │
        ├── Dense search  (Qdrant top-20 child chunks by cosine similarity)
        │
        ├── Sparse search (BM25 top-20 child chunks)
        │
        ├── RRF fusion    (merge + score → top-10)
        │
        ├── Abstention guard (max_rrf < 0.01 → abstain)
        │
        └── Hierarchical mapping (child → parent section via parent_id)

Usage:
    from advanced_rag.retrieval import HybridRetriever
    retriever = HybridRetriever()
    result = retriever.retrieve("Hồ sơ đăng ký khai sinh gồm những gì?")
"""

from __future__ import annotations

import logging
import os
import pickle
from dataclasses import dataclass, field
from typing import Any

from dotenv import load_dotenv
from openai import OpenAI
from qdrant_client import QdrantClient
from qdrant_client.http import models as qmodels
from rank_bm25 import BM25Okapi

load_dotenv()

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")

# ---------------------------------------------------------------------------
# TODO: Configure in .env
# ---------------------------------------------------------------------------
OPENAI_API_KEY: str = os.environ.get("OPENAI_API_KEY", "")
QDRANT_URL: str = os.environ.get("QDRANT_URL", "https://your-cluster.qdrant.io")
QDRANT_API_KEY: str = os.environ.get("QDRANT_API_KEY", "")
BM25_INDEX_PATH: str = os.environ.get("BM25_INDEX_PATH", "advanced_rag/bm25_index.pkl")

EMBEDDING_MODEL: str = "text-embedding-3-small"
CHILD_COLLECTION: str = "thu_tuc_child_chunks"
PARENT_COLLECTION: str = "thu_tuc_parent_sections"

# RRF hyper-parameters
RRF_K: int = 60             # standard RRF constant
TOP_DENSE: int = 20         # dense retrieval candidate count
TOP_BM25: int = 20          # BM25 candidate count
TOP_FINAL: int = 10         # final results after RRF

# Abstention threshold: if the best RRF score is below this, we abstain
ABSTENTION_THRESHOLD: float = 0.01


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

@dataclass
class RetrievedParent:
    """A parent section returned after hierarchical mapping."""
    parent_id: str
    ma_thu_tuc: str
    linh_vuc: str
    ngay_hieu_luc: str
    co_quan: str
    ten_thu_tuc: str
    text: str
    rrf_score: float                  # max RRF score among children that mapped to this parent
    child_ids: list[str] = field(default_factory=list)  # contributing child chunk IDs


@dataclass
class RetrievalResult:
    """Top-level result returned by HybridRetriever.retrieve()."""
    abstained: bool
    abstain_reason: str
    parents: list[RetrievedParent]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _tokenize(text: str) -> list[str]:
    """Lowercase whitespace tokenizer (must match ingestion.py)."""
    return text.lower().split()


def _embed_query(client: OpenAI, query: str) -> list[float]:
    """Embed a single query string using OpenAI."""
    response = client.embeddings.create(model=EMBEDDING_MODEL, input=[query])
    return response.data[0].embedding


def _rrf_score(rank: int, k: int = RRF_K) -> float:
    """Compute the RRF score contribution for a single ranker at *rank* (0-indexed)."""
    return 1.0 / (k + rank + 1)


# ---------------------------------------------------------------------------
# Main retriever class
# ---------------------------------------------------------------------------

class HybridRetriever:
    """
    Combines dense (Qdrant) and sparse (BM25) retrieval, fuses results with
    RRF, applies an abstention guard, then maps child chunks to parent sections.
    """

    def __init__(self) -> None:
        if not OPENAI_API_KEY:
            raise EnvironmentError("OPENAI_API_KEY is not set.")
        if not QDRANT_URL or QDRANT_URL == "https://your-cluster.qdrant.io":
            raise EnvironmentError("QDRANT_URL is not set.")

        self.openai = OpenAI(api_key=OPENAI_API_KEY)
        self.qdrant = QdrantClient(url=QDRANT_URL, api_key=QDRANT_API_KEY or None)
        self._bm25: BM25Okapi | None = None
        self._bm25_ids: list[str] = []  # Qdrant point IDs aligned with BM25 corpus rows

    # ------------------------------------------------------------------
    # BM25 lazy load
    # ------------------------------------------------------------------

    def _load_bm25(self) -> None:
        """Load the BM25 index from disk (lazy, called once)."""
        if self._bm25 is not None:
            return
        try:
            with open(BM25_INDEX_PATH, "rb") as f:
                data = pickle.load(f)
            self._bm25 = data["model"]
            self._bm25_ids = data["doc_ids"]
            logger.info("BM25 index loaded: %d documents.", len(self._bm25_ids))
        except FileNotFoundError:
            raise FileNotFoundError(
                f"BM25 index not found at '{BM25_INDEX_PATH}'. "
                "Run ingestion.py first to build it."
            )

    # ------------------------------------------------------------------
    # Dense retrieval
    # ------------------------------------------------------------------

    def _dense_search(
        self,
        query_vector: list[float],
        linh_vuc: str | None = None,
        top_k: int = TOP_DENSE,
    ) -> list[dict[str, Any]]:
        """
        Search Qdrant for the top-k child chunks most similar to *query_vector*.

        Parameters
        ----------
        query_vector: Embedded query.
        linh_vuc:     Optional filter — restrict results to a specific field/area.
        top_k:        Number of results to return.

        Returns
        -------
        List of dicts with keys: id, score, payload.
        """
        query_filter: qmodels.Filter | None = None
        if linh_vuc:
            query_filter = qmodels.Filter(
                must=[
                    qmodels.FieldCondition(
                        key="linh_vuc",
                        match=qmodels.MatchValue(value=linh_vuc),
                    )
                ]
            )

        hits = self.qdrant.search(
            collection_name=CHILD_COLLECTION,
            query_vector=query_vector,
            query_filter=query_filter,
            limit=top_k,
            with_payload=True,
        )
        return [{"id": str(h.id), "score": h.score, "payload": h.payload} for h in hits]

    # ------------------------------------------------------------------
    # BM25 retrieval
    # ------------------------------------------------------------------

    def _bm25_search(self, query: str, top_k: int = TOP_BM25) -> list[dict[str, Any]]:
        """
        Retrieve top-k child chunks by BM25 keyword matching.

        Returns
        -------
        List of dicts with keys: id, score.
        (Payload is retrieved from Qdrant later during the parent-mapping phase.)
        """
        self._load_bm25()
        tokens = _tokenize(query)
        scores = self._bm25.get_scores(tokens)  # type: ignore[union-attr]

        # Get top-k indices sorted by descending score
        indexed = sorted(enumerate(scores), key=lambda x: x[1], reverse=True)[:top_k]
        return [{"id": self._bm25_ids[i], "score": float(s)} for i, s in indexed]

    # ------------------------------------------------------------------
    # RRF fusion
    # ------------------------------------------------------------------

    @staticmethod
    def _rrf_fusion(
        dense_results: list[dict[str, Any]],
        bm25_results: list[dict[str, Any]],
        top_k: int = TOP_FINAL,
    ) -> list[dict[str, Any]]:
        """
        Reciprocal Rank Fusion.

        Formula: RRF(d) = Σ  1 / (k + rank_r(d))
                            r ∈ {dense, bm25}

        Parameters
        ----------
        dense_results: Ranked list from dense retrieval (ordered best-first).
        bm25_results:  Ranked list from BM25 (ordered best-first).
        top_k:         How many fused results to return.

        Returns
        -------
        Top-k results ordered by descending RRF score. Each element has:
            id, rrf_score.
        """
        rrf_scores: dict[str, float] = {}

        for rank, item in enumerate(dense_results):
            doc_id = item["id"]
            rrf_scores[doc_id] = rrf_scores.get(doc_id, 0.0) + _rrf_score(rank)

        for rank, item in enumerate(bm25_results):
            doc_id = item["id"]
            rrf_scores[doc_id] = rrf_scores.get(doc_id, 0.0) + _rrf_score(rank)

        ranked = sorted(rrf_scores.items(), key=lambda x: x[1], reverse=True)[:top_k]
        return [{"id": doc_id, "rrf_score": score} for doc_id, score in ranked]

    # ------------------------------------------------------------------
    # Hierarchical child → parent mapping
    # ------------------------------------------------------------------

    def _fetch_child_payloads(self, child_ids: list[str]) -> dict[str, dict[str, Any]]:
        """
        Fetch payloads for a list of child chunk IDs from Qdrant.

        Returns
        -------
        Dict mapping child_id → payload dict.
        """
        records = self.qdrant.retrieve(
            collection_name=CHILD_COLLECTION,
            ids=child_ids,
            with_payload=True,
        )
        return {str(r.id): r.payload for r in records}  # type: ignore[union-attr]

    def _fetch_parent_payloads(self, parent_ids: list[str]) -> dict[str, dict[str, Any]]:
        """
        Fetch payloads for a list of parent section IDs from Qdrant.

        Returns
        -------
        Dict mapping parent_id → payload dict.
        """
        records = self.qdrant.retrieve(
            collection_name=PARENT_COLLECTION,
            ids=parent_ids,
            with_payload=True,
        )
        return {str(r.id): r.payload for r in records}  # type: ignore[union-attr]

    def _map_to_parents(
        self,
        fused: list[dict[str, Any]],
    ) -> list[RetrievedParent]:
        """
        Resolve each fused child chunk to its parent section.

        Steps:
        1. Fetch child payloads → extract parent_ids.
        2. Deduplicate parent_ids.
        3. Fetch parent payloads.
        4. Build RetrievedParent list, keeping the highest RRF score per parent.
        """
        child_ids = [item["id"] for item in fused]
        child_payloads = self._fetch_child_payloads(child_ids)

        # Map parent_id → best rrf_score and contributing child_ids
        parent_best_rrf: dict[str, float] = {}
        parent_children: dict[str, list[str]] = {}

        for item in fused:
            cid = item["id"]
            payload = child_payloads.get(cid, {})
            pid = payload.get("parent_id", cid)  # fallback: treat child as its own parent

            if pid not in parent_best_rrf or item["rrf_score"] > parent_best_rrf[pid]:
                parent_best_rrf[pid] = item["rrf_score"]

            parent_children.setdefault(pid, []).append(cid)

        # Fetch unique parent payloads
        unique_parent_ids = list(parent_best_rrf.keys())
        parent_payloads = self._fetch_parent_payloads(unique_parent_ids)

        results: list[RetrievedParent] = []
        for pid in unique_parent_ids:
            pp = parent_payloads.get(pid, {})
            # Fallback: if parent not found in PARENT_COLLECTION, use child payload
            if not pp:
                # use first contributing child's payload as a stand-in
                first_child_id = parent_children[pid][0]
                pp = child_payloads.get(first_child_id, {})

            results.append(
                RetrievedParent(
                    parent_id=pid,
                    ma_thu_tuc=pp.get("ma_thu_tuc", ""),
                    linh_vuc=pp.get("linh_vuc", ""),
                    ngay_hieu_luc=pp.get("ngay_hieu_luc", ""),
                    co_quan=pp.get("co_quan", ""),
                    ten_thu_tuc=pp.get("ten_thu_tuc", ""),
                    text=pp.get("text", ""),
                    rrf_score=parent_best_rrf[pid],
                    child_ids=parent_children[pid],
                )
            )

        # Sort by descending RRF score
        results.sort(key=lambda x: x.rrf_score, reverse=True)
        return results

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def retrieve(
        self,
        query: str,
        linh_vuc: str | None = None,
    ) -> RetrievalResult:
        """
        Run the full hybrid retrieval pipeline for *query*.

        Parameters
        ----------
        query:    Natural language question (Vietnamese).
        linh_vuc: Optional field filter (e.g. "Hộ tịch").

        Returns
        -------
        RetrievalResult with .abstained flag and .parents list.
        """
        logger.info("Embedding query …")
        query_vector = _embed_query(self.openai, query)

        logger.info("Dense search (top-%d) …", TOP_DENSE)
        dense_results = self._dense_search(query_vector, linh_vuc=linh_vuc)

        logger.info("BM25 search (top-%d) …", TOP_BM25)
        bm25_results = self._bm25_search(query)

        logger.info("RRF fusion (top-%d) …", TOP_FINAL)
        fused = self._rrf_fusion(dense_results, bm25_results)

        # --- Abstention guard -------------------------------------------
        if not fused:
            return RetrievalResult(
                abstained=True,
                abstain_reason="Không đủ thông tin",
                parents=[],
            )

        max_rrf = fused[0]["rrf_score"]
        if max_rrf < ABSTENTION_THRESHOLD:
            logger.info(
                "Max RRF score %.4f < threshold %.4f → abstaining.",
                max_rrf,
                ABSTENTION_THRESHOLD,
            )
            return RetrievalResult(
                abstained=True,
                abstain_reason="Không đủ thông tin",
                parents=[],
            )

        # --- Hierarchical mapping ---------------------------------------
        logger.info("Mapping %d child chunks to parent sections …", len(fused))
        parents = self._map_to_parents(fused)

        return RetrievalResult(
            abstained=False,
            abstain_reason="",
            parents=parents,
        )


# ---------------------------------------------------------------------------
# Quick CLI smoke test
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import sys

    query_str = " ".join(sys.argv[1:]) or "Hồ sơ đăng ký khai sinh gồm những gì?"
    retriever = HybridRetriever()
    result = retriever.retrieve(query_str)

    if result.abstained:
        print(f"ABSTAINED: {result.abstain_reason}")
    else:
        print(f"Retrieved {len(result.parents)} parent sections:")
        for p in result.parents:
            print(f"  [{p.ma_thu_tuc}] RRF={p.rrf_score:.4f}  {p.ten_thu_tuc[:60]}")
