from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parents[1]
MODEL_NAME = "gpt-4o-mini"
EMBEDDING_MODEL = "text-embedding-3-small"
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
HAS_OPENAI_API_KEY = bool(OPENAI_API_KEY)
HAS_GROQ_API_KEY = bool(GROQ_API_KEY)
MAX_CONCURRENT = 2
TOP_K = 5
PAIRWISE_BASE_TOP_K = 3
CHUNK_SIZE = 500
CHUNK_OVERLAP = 50
CHROMA_DIR = str(PROJECT_ROOT / "chroma_db")
DEFAULT_RANDOM_STATE = 42
REQUEST_TIMEOUT = 45
INDEX_METADATA_FILE = PROJECT_ROOT / "chroma_db" / "index_meta.json"

OPENAI_PRICING = {
    "gpt-4o-mini_input_per_1k": 0.00015,
    "gpt-4o-mini_output_per_1k": 0.00060,
    "text-embedding-3-small_per_1k": 0.00002,
}

GROQ_PRICING = {
    "llama-guard-3-8b_per_1k": 0.0,
}
