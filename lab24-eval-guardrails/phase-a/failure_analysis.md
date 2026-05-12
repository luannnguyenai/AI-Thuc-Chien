# Failure Analysis

## Bottom-10 Lowest-Scoring Questions

| Rank | Question | Evolution Type | Faithfulness | Answer Relevancy | Context Precision | Context Recall | Cluster |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | What are the key design concerns engineers should consider for deployment in an AI/ML system? | simple | 0.800 | 0.700 | 0.900 | 0.600 | Shallow Retrieval / Off-topic Chunks |
| 2 | What is the primary engineering purpose of ensuring a stable data contract during LLM fine-tuning? | simple | 1.000 | 1.000 | 0.800 | 0.900 | Shallow Retrieval / Off-topic Chunks |
| 3 | What are the key design considerations and operational metrics that engineers must focus on to ensure adversarial robustness in AI systems? | multi_context | 1.000 | 1.000 | 1.000 | 0.800 | Multi-hop Reasoning Failures |
| 4 | What are the key design considerations and operational metrics that engineers must focus on for effective PII handling in a mature pipeline? | multi_context | 1.000 | 1.000 | 1.000 | 0.800 | Multi-hop Reasoning Failures |
| 5 | What is the purpose of defining baseline heuristics in RAG systems? | simple | 1.000 | 1.000 | 1.000 | 1.000 | Shallow Retrieval / Off-topic Chunks |
| 6 | What trade-offs should engineers consider when implementing hallucination detection in a mature pipeline, especially regarding the stability of the data contract and operational metrics? | reasoning | 1.000 | 1.000 | 1.000 | 1.000 | Multi-hop Reasoning Failures |
| 7 | What are the trade-offs and design decisions that engineers must consider for latency optimization in a mature pipeline? | reasoning | 1.000 | 1.000 | 1.000 | 1.000 | Multi-hop Reasoning Failures |
| 8 | What are the trade-offs and design decisions involved in ensuring stable data contracts and sufficient telemetry for model serving? | reasoning | 1.000 | 1.000 | 1.000 | 1.000 | Multi-hop Reasoning Failures |
| 9 | What are the trade-offs and design decisions that engineers must consider when implementing A/B testing in a mature pipeline? | reasoning | 1.000 | 1.000 | 1.000 | 1.000 | Multi-hop Reasoning Failures |
| 10 | What are the trade-offs and design decisions that engineers must consider when implementing feature stores in a machine learning pipeline? | reasoning | 1.000 | 1.000 | 1.000 | 1.000 | Multi-hop Reasoning Failures |

## Failure Clusters

### Multi-hop Reasoning Failures
- Pattern: Reasoning or multi-context questions score poorly on both context precision and context recall, indicating the retriever fails to surface complementary evidence chunks for synthesis.
- Example Questions:
  - What are the key design considerations and operational metrics that engineers must focus on to ensure adversarial robustness in AI systems?
  - What are the key design considerations and operational metrics that engineers must focus on for effective PII handling in a mature pipeline?
  - What trade-offs should engineers consider when implementing hallucination detection in a mature pipeline, especially regarding the stability of the data contract and operational metrics?
- Root Cause: The retriever is selecting semantically adjacent chunks from one document instead of assembling evidence across multiple related documents, so the generator never sees the full chain of facts it needs.
- Proposed Fix: Increase retrieval breadth for complex queries (`top_k` from 5 to 8), add hybrid BM25 + vector retrieval, and rerank with a cross-encoder such as Cohere Rerank before generation.

### Shallow Retrieval / Off-topic Chunks
- Pattern: Context precision is low while faithfulness remains acceptable, which means the LLM stays relatively grounded but receives noisy or partially irrelevant chunks.
- Example Questions:
  - What are the key design concerns engineers should consider for deployment in an AI/ML system?
  - What is the primary engineering purpose of ensuring a stable data contract during LLM fine-tuning?
  - What is the purpose of defining baseline heuristics in RAG systems?
- Root Cause: Embedding-only retrieval overweights broad topical similarity, so tangential paragraphs outrank chunks that directly answer the question.
- Proposed Fix: Add lexical filtering on key nouns, switch to hybrid search, and tighten chunk granularity or chunk overlap to reduce mixed-topic chunks.
