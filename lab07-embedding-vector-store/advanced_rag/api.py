"""
Module 5: api.py
=================
FastAPI REST API exposing the Advanced RAG pipeline.

Endpoints
---------
  POST /query   → Run the full RAG pipeline and return an answer with citations.
  GET  /health  → Simple health-check.

Request / Response shapes
-------------------------
  POST /query
    Request  : {"query": "<string>", "linh_vuc": "<string|null>"}
    Response : {
                  "answer":        "<string>",
                  "citations":     ["<ma_thu_tuc>", …],
                  "abstained":     <bool>,
                  "retrieved_docs": <int>
               }

Run locally:
    uvicorn advanced_rag.api:app --reload --host 0.0.0.0 --port 8000
"""

from __future__ import annotations

import logging
import os
import time
from contextlib import asynccontextmanager
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from advanced_rag.context_builder import ContextBuilder
from advanced_rag.generator import Generator
from advanced_rag.retrieval import HybridRetriever

load_dotenv()

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")

# ---------------------------------------------------------------------------
# Application-wide singletons (initialised once at startup)
# ---------------------------------------------------------------------------

_retriever: HybridRetriever | None = None
_context_builder: ContextBuilder | None = None
_generator: Generator | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):  # type: ignore[type-arg]
    """
    FastAPI lifespan context manager.
    Initialise expensive singletons on startup; clean up on shutdown.
    """
    global _retriever, _context_builder, _generator
    logger.info("Initialising RAG pipeline components …")
    try:
        _retriever = HybridRetriever()
        _context_builder = ContextBuilder()
        _generator = Generator()
        logger.info("RAG pipeline ready.")
    except Exception as exc:
        logger.error("Failed to initialise pipeline: %s", exc)
        raise
    yield
    logger.info("Shutting down.")


# ---------------------------------------------------------------------------
# FastAPI app
# ---------------------------------------------------------------------------

app = FastAPI(
    title="Thủ Tục Hành Chính — Advanced RAG API",
    description=(
        "Advanced Retrieval-Augmented Generation pipeline for Vietnamese "
        "administrative procedures (thủ tục hành chính)."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# Allow all origins during development (tighten for production)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Request / Response schemas (Pydantic)
# ---------------------------------------------------------------------------

class QueryRequest(BaseModel):
    """Input schema for POST /query."""
    query: str = Field(..., min_length=1, description="User question in Vietnamese.")
    linh_vuc: str | None = Field(
        None,
        description=(
            "Optional field/area filter (e.g. 'Hộ tịch'). "
            "When provided, retrieval is restricted to documents in that field."
        ),
    )


class QueryResponse(BaseModel):
    """Output schema for POST /query."""
    answer: str = Field(..., description="Generated answer (Vietnamese).")
    citations: list[str] = Field(..., description="List of ma_thu_tuc codes cited in the answer.")
    abstained: bool = Field(..., description="True if the pipeline could not find relevant information.")
    retrieved_docs: int = Field(..., description="Number of parent sections retrieved before generation.")


# ---------------------------------------------------------------------------
# Middleware: request timing log
# ---------------------------------------------------------------------------

@app.middleware("http")
async def log_request_time(request: Request, call_next):  # type: ignore[type-arg]
    start = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - start) * 1000
    logger.info("%s %s → %d (%.0f ms)", request.method, request.url.path, response.status_code, elapsed_ms)
    return response


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.get("/health", summary="Health check")
async def health() -> dict[str, str]:
    """Return a simple status message to confirm the service is running."""
    return {"status": "ok", "service": "advanced-rag-vn"}


@app.post("/query", response_model=QueryResponse, summary="Run RAG pipeline")
async def query_endpoint(request: QueryRequest) -> QueryResponse:
    """
    Execute the full Advanced RAG pipeline:

    1. Hybrid retrieval (BM25 + dense → RRF).
    2. Abstention guard.
    3. Hierarchical child → parent mapping.
    4. Context building with section detection + XML wrapping.
    5. Grounded generation via GPT-4o-mini.
    6. Citation extraction.
    """
    if _retriever is None or _context_builder is None or _generator is None:
        raise HTTPException(status_code=503, detail="Pipeline not initialised.")

    # --- Step 1: Retrieval ------------------------------------------------
    try:
        retrieval_result = _retriever.retrieve(
            query=request.query,
            linh_vuc=request.linh_vuc,
        )
    except Exception as exc:
        logger.exception("Retrieval error: %s", exc)
        raise HTTPException(status_code=500, detail=f"Retrieval error: {exc}") from exc

    if retrieval_result.abstained:
        return QueryResponse(
            answer=(
                "Không tìm thấy thông tin liên quan trong dữ liệu hiện có. "
                "Vui lòng liên hệ cơ quan có thẩm quyền để được hỗ trợ."
            ),
            citations=[],
            abstained=True,
            retrieved_docs=0,
        )

    # --- Step 2: Context building -----------------------------------------
    try:
        xml_context = _context_builder.build(retrieval_result.parents)
    except Exception as exc:
        logger.exception("Context building error: %s", exc)
        raise HTTPException(status_code=500, detail=f"Context building error: {exc}") from exc

    # --- Step 3: Generation -----------------------------------------------
    try:
        gen_response = _generator.generate(
            xml_context=xml_context,
            query=request.query,
            abstained=retrieval_result.abstained,
        )
    except Exception as exc:
        logger.exception("Generation error: %s", exc)
        raise HTTPException(status_code=500, detail=f"Generation error: {exc}") from exc

    return QueryResponse(
        answer=gen_response.answer,
        citations=gen_response.citations,
        abstained=gen_response.abstained,
        retrieved_docs=len(retrieval_result.parents),
    )


# ---------------------------------------------------------------------------
# Dev entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("advanced_rag.api:app", host="0.0.0.0", port=8000, reload=True)
