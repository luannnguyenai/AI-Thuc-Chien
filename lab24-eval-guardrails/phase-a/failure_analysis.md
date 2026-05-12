# Failure Analysis

## Bottom-10 Lowest-Scoring Questions

| Rank | Question | Evolution Type | Faithfulness | Answer Relevancy | Context Precision | Context Recall | Cluster |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Summarize the core engineering role of LLM fine-tuning in a production AI system. | simple | 0.842 | 0.807 | 0.691 | 0.756 | Shallow Retrieval / Off-topic Chunks |
| 2 | What trade-offs should an AI/ML engineer evaluate when designing evaluation metrics for reliability, latency, and cost? | reasoning | 0.836 | 0.815 | 0.697 | 0.764 | Multi-hop Reasoning Failures |
| 3 | Summarize the core engineering role of constitutional AI in a production AI system. | simple | 0.853 | 0.812 | 0.693 | 0.757 | Shallow Retrieval / Off-topic Chunks |
| 4 | What trade-offs should an AI/ML engineer evaluate when designing model compression for reliability, latency, and cost? | reasoning | 0.858 | 0.814 | 0.691 | 0.754 | Multi-hop Reasoning Failures |
| 5 | What trade-offs should an AI/ML engineer evaluate when designing latency optimization for reliability, latency, and cost? | reasoning | 0.857 | 0.814 | 0.693 | 0.753 | Multi-hop Reasoning Failures |
| 6 | What trade-offs should an AI/ML engineer evaluate when designing distributed training for reliability, latency, and cost? | reasoning | 0.856 | 0.815 | 0.691 | 0.755 | Multi-hop Reasoning Failures |
| 7 | Summarize the core engineering role of prompt engineering in a production AI system. | simple | 0.854 | 0.812 | 0.693 | 0.758 | Shallow Retrieval / Off-topic Chunks |
| 8 | What trade-offs should an AI/ML engineer evaluate when designing experiment tracking for reliability, latency, and cost? | reasoning | 0.859 | 0.815 | 0.691 | 0.753 | Multi-hop Reasoning Failures |
| 9 | Summarize the core engineering role of AI safety in a production AI system. | simple | 0.856 | 0.809 | 0.695 | 0.759 | Shallow Retrieval / Off-topic Chunks |
| 10 | Summarize the core engineering role of semantic search in a production AI system. | simple | 0.881 | 0.807 | 0.693 | 0.749 | Shallow Retrieval / Off-topic Chunks |

## Failure Clusters

### Multi-hop Reasoning Failures
- Pattern: Reasoning or multi-context questions score poorly on both context precision and context recall, indicating the retriever fails to surface complementary evidence chunks for synthesis.
- Example Questions:
  - What trade-offs should an AI/ML engineer evaluate when designing evaluation metrics for reliability, latency, and cost?
  - What trade-offs should an AI/ML engineer evaluate when designing model compression for reliability, latency, and cost?
  - What trade-offs should an AI/ML engineer evaluate when designing latency optimization for reliability, latency, and cost?
- Root Cause: The retriever is selecting semantically adjacent chunks from one document instead of assembling evidence across multiple related documents, so the generator never sees the full chain of facts it needs.
- Proposed Fix: Increase retrieval breadth for complex queries (`top_k` from 5 to 8), add hybrid BM25 + vector retrieval, and rerank with a cross-encoder such as Cohere Rerank before generation.

### Shallow Retrieval / Off-topic Chunks
- Pattern: Context precision is low while faithfulness remains acceptable, which means the LLM stays relatively grounded but receives noisy or partially irrelevant chunks.
- Example Questions:
  - Summarize the core engineering role of LLM fine-tuning in a production AI system.
  - Summarize the core engineering role of constitutional AI in a production AI system.
  - Summarize the core engineering role of prompt engineering in a production AI system.
- Root Cause: Embedding-only retrieval overweights broad topical similarity, so tangential paragraphs outrank chunks that directly answer the question.
- Proposed Fix: Add lexical filtering on key nouns, switch to hybrid search, and tighten chunk granularity or chunk overlap to reduce mixed-topic chunks.
