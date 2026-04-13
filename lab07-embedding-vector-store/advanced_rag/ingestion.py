"""
Module 1: ingestion.py
======================
Ingestion pipeline for Vietnamese administrative procedures.

Responsibilities:
- Load JSON documents with fields: ma_thu_tuc, ten_thu_tuc, linh_vuc,
  co_quan, ngay_hieu_luc, noi_dung
- Hierarchical chunking:
    * Child chunks  : 300-500 tokens, 50-token overlap  → stored in Qdrant for retrieval
    * Parent sections: 1000-1500 tokens                 → stored in Qdrant for context injection
- Embed child chunks via OpenAI text-embedding-3-small
- Index everything into Qdrant Cloud with rich metadata
- Build + persist BM25 index (child chunks only) to disk via pickle

Usage:
    python -m advanced_rag.ingestion --input data/thu_tuc.json
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import pickle
import re
import time
import uuid
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from openai import OpenAI
from qdrant_client import QdrantClient
from qdrant_client.http import models as qmodels
from rank_bm25 import BM25Okapi

# ---------------------------------------------------------------------------
# Load environment variables from .env (OPENAI_API_KEY, QDRANT_URL, ...)
# ---------------------------------------------------------------------------
load_dotenv()

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")

# ---------------------------------------------------------------------------
# TODO: Configure these values in your .env file
# ---------------------------------------------------------------------------
OPENAI_API_KEY: str = os.environ.get("OPENAI_API_KEY", "")
QDRANT_URL: str = os.environ.get("QDRANT_URL", "https://your-cluster.qdrant.io")
QDRANT_API_KEY: str = os.environ.get("QDRANT_API_KEY", "")

EMBEDDING_MODEL: str = "text-embedding-3-small"
EMBEDDING_DIM: int = 1536  # text-embedding-3-small output dimension

# Qdrant collection names
CHILD_COLLECTION: str = "thu_tuc_child_chunks"
PARENT_COLLECTION: str = "thu_tuc_parent_sections"

# Chunking parameters (token ≈ 4 chars for Vietnamese; we use whitespace-split words as proxy)
CHILD_CHUNK_TOKENS: int = 400       # target child chunk size
CHILD_CHUNK_OVERLAP: int = 50       # overlap between consecutive child chunks
PARENT_CHUNK_TOKENS: int = 1200     # target parent section size

# BM25 index path
BM25_INDEX_PATH: str = os.environ.get("BM25_INDEX_PATH", "advanced_rag/bm25_index.pkl")

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _tokenize(text: str) -> list[str]:
    """Whitespace tokenizer used by both chunker and BM25."""
    return text.lower().split()


def _word_count(text: str) -> int:
    return len(text.split())


def _chunk_text(text: str, target_tokens: int, overlap: int) -> list[str]:
    """
    Split *text* into overlapping chunks of approximately *target_tokens* words.

    Parameters
    ----------
    text:          Input string to chunk.
    target_tokens: Target number of words per chunk.
    overlap:       Number of words to repeat at the start of each new chunk.

    Returns
    -------
    List of chunk strings.
    """
    words = text.split()
    if not words:
        return []

    chunks: list[str] = []
    start = 0
    while start < len(words):
        end = min(start + target_tokens, len(words))
        chunks.append(" ".join(words[start:end]))
        if end == len(words):
            break
        start += target_tokens - overlap  # slide forward with overlap
    return chunks


def _embed_batch(client: OpenAI, texts: list[str], batch_size: int = 100) -> list[list[float]]:
    """
    Embed a list of texts in batches to respect API rate limits.

    Parameters
    ----------
    client:     Initialised OpenAI client.
    texts:      List of strings to embed.
    batch_size: Number of texts per API call.

    Returns
    -------
    List of embedding vectors (each vector is list[float]).
    """
    all_embeddings: list[list[float]] = []
    for i in range(0, len(texts), batch_size):
        batch = texts[i : i + batch_size]
        logger.info("Embedding batch %d/%d …", i // batch_size + 1, (len(texts) - 1) // batch_size + 1)
        response = client.embeddings.create(model=EMBEDDING_MODEL, input=batch)
        all_embeddings.extend([item.embedding for item in response.data])
        time.sleep(0.5)  # gentle rate-limit back-off
    return all_embeddings


def _ensure_collection(qdrant: QdrantClient, name: str, vector_size: int) -> None:
    """Create Qdrant collection if it does not exist yet."""
    existing = [c.name for c in qdrant.get_collections().collections]
    if name not in existing:
        qdrant.create_collection(
            collection_name=name,
            vectors_config=qmodels.VectorParams(
                size=vector_size,
                distance=qmodels.Distance.COSINE,
            ),
        )
        logger.info("Created Qdrant collection '%s'.", name)
    else:
        logger.info("Qdrant collection '%s' already exists; skipping creation.", name)


# ---------------------------------------------------------------------------
# Main ingestion class
# ---------------------------------------------------------------------------

class IngestionPipeline:
    """
    End-to-end ingestion for Vietnamese administrative procedure documents.

    Workflow
    --------
    1. Load raw JSON documents.
    2. Build parent sections (large chunks ~1200 words).
    3. Build child chunks (small chunks ~400 words, 50-word overlap) with parent_id.
    4. Embed child chunks via OpenAI.
    5. Insert parent sections AND child chunks into separate Qdrant collections.
    6. Build + save BM25 index over child chunk texts.
    """

    def __init__(self) -> None:
        if not OPENAI_API_KEY:
            raise EnvironmentError("OPENAI_API_KEY is not set. Add it to your .env file.")
        if not QDRANT_URL or QDRANT_URL == "https://your-cluster.qdrant.io":
            raise EnvironmentError("QDRANT_URL is not set. Add it to your .env file.")

        self.openai = OpenAI(api_key=OPENAI_API_KEY)
        self.qdrant = QdrantClient(url=QDRANT_URL, api_key=QDRANT_API_KEY or None)

        # Ensure Qdrant collections exist
        _ensure_collection(self.qdrant, CHILD_COLLECTION, EMBEDDING_DIM)
        _ensure_collection(self.qdrant, PARENT_COLLECTION, EMBEDDING_DIM)

    # ------------------------------------------------------------------
    # Public entry point
    # ------------------------------------------------------------------

    def ingest(self, documents: list[dict[str, Any]]) -> None:
        """
        Ingest a list of document dicts into Qdrant and build BM25 index.

        Each document dict must have keys:
            ma_thu_tuc, ten_thu_tuc, linh_vuc, co_quan, ngay_hieu_luc, noi_dung
        """
        child_points: list[qmodels.PointStruct] = []
        # Parent sections are stored WITHOUT embeddings (no vector search on parents).
        # We store them in a simple Qdrant collection and retrieve by parent_id filter.
        # Because Qdrant requires vectors, we store a zero-vector as placeholder.
        parent_points: list[qmodels.PointStruct] = []
        bm25_corpus: list[list[str]] = []  # tokenised child chunks for BM25

        for doc in documents:
            ma = doc["ma_thu_tuc"]
            noi_dung: str = doc.get("noi_dung", "")
            if not noi_dung.strip():
                logger.warning("Document %s has empty noi_dung — skipping.", ma)
                continue

            common_meta = {
                "ma_thu_tuc": ma,
                "ten_thu_tuc": doc.get("ten_thu_tuc", ""),
                "linh_vuc": doc.get("linh_vuc", ""),
                "co_quan": doc.get("co_quan", ""),
                "ngay_hieu_luc": doc.get("ngay_hieu_luc", ""),
            }

            # --- Parent sections -------------------------------------------
            parent_texts = _chunk_text(noi_dung, PARENT_CHUNK_TOKENS, overlap=0)
            parent_ids: list[str] = []
            for p_idx, p_text in enumerate(parent_texts):
                p_id = str(uuid.uuid4())
                parent_ids.append(p_id)
                parent_points.append(
                    qmodels.PointStruct(
                        id=p_id,
                        # Zero-vector placeholder; parents are fetched by filter, not ANN.
                        vector=[0.0] * EMBEDDING_DIM,
                        payload={
                            **common_meta,
                            "text": p_text,
                            "section_index": p_idx,
                            "chunk_type": "parent",
                        },
                    )
                )

            # --- Child chunks -------------------------------------------------
            child_texts = _chunk_text(noi_dung, CHILD_CHUNK_TOKENS, CHILD_CHUNK_OVERLAP)
            for c_idx, c_text in enumerate(child_texts):
                # Each child references the parent section it overlaps most with.
                # Simple heuristic: map child index linearly to parent index.
                parent_idx = min(int(c_idx * len(parent_texts) / max(len(child_texts), 1)), len(parent_ids) - 1)
                p_id = parent_ids[parent_idx]
                c_id = str(uuid.uuid4())
                child_points.append(
                    qmodels.PointStruct(
                        id=c_id,
                        vector=[],  # filled in after embedding
                        payload={
                            **common_meta,
                            "text": c_text,
                            "parent_id": p_id,
                            "chunk_index": c_idx,
                            "chunk_type": "child",
                        },
                    )
                )
                bm25_corpus.append(_tokenize(c_text))

        if not child_points:
            logger.warning("No child chunks produced — check your input data.")
            return

        # --- Embed child chunks -------------------------------------------
        child_texts_raw = [p.payload["text"] for p in child_points]  # type: ignore[index]
        embeddings = _embed_batch(self.openai, child_texts_raw)
        for point, emb in zip(child_points, embeddings):
            point.vector = emb

        # --- Upsert into Qdrant -------------------------------------------
        logger.info("Upserting %d child chunks into '%s' …", len(child_points), CHILD_COLLECTION)
        self.qdrant.upsert(collection_name=CHILD_COLLECTION, points=child_points)

        logger.info("Upserting %d parent sections into '%s' …", len(parent_points), PARENT_COLLECTION)
        self.qdrant.upsert(collection_name=PARENT_COLLECTION, points=parent_points)

        # --- Build + save BM25 index --------------------------------------
        bm25 = BM25Okapi(bm25_corpus)
        bm25_meta = {
            "model": bm25,
            "doc_ids": [p.id for p in child_points],
        }
        Path(BM25_INDEX_PATH).parent.mkdir(parents=True, exist_ok=True)
        with open(BM25_INDEX_PATH, "wb") as f:
            pickle.dump(bm25_meta, f)
        logger.info("BM25 index saved to '%s' (%d docs).", BM25_INDEX_PATH, len(bm25_corpus))


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def _load_json(path: str) -> list[dict[str, Any]]:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return data if isinstance(data, list) else [data]


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest Vietnamese administrative procedures into Qdrant + BM25.")
    parser.add_argument("--input", required=True, help="Path to JSON file with documents.")
    args = parser.parse_args()

    documents = _load_json(args.input)
    logger.info("Loaded %d documents from '%s'.", len(documents), args.input)

    pipeline = IngestionPipeline()
    pipeline.ingest(documents)
    logger.info("Ingestion complete.")


if __name__ == "__main__":
    main()
