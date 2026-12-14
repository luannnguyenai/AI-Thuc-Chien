"""
Advanced RAG Pipeline for Vietnamese Administrative Procedures (Thủ tục hành chính).

Architecture:
    Query → Hybrid Search (BM25 + Dense) → RRF Fusion
    → Hierarchical Child-to-Parent Mapping
    → Section Detection with Fallback
    → Context Reorder + Token Cap
    → XML Augmentation
    → LLM Generation with Grounding + Citation
    → Abstention Guard
"""

__version__ = "1.0.0"
