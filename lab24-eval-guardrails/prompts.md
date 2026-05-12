# Prompt Log

This file records the prompts defined in the repository for live-model execution paths. The local run used deterministic fallbacks because provider keys were not injected into the environment.

## Phase A / Shared RAG Generation

**Purpose:** answer a user query from retrieved context in `src/rag_pipeline.py`.

**System Prompt**

```text
Answer factually and concisely from the context.
```

**User Prompt**

```text
You are an AI/ML engineering assistant. Answer only using the provided context. If the context is insufficient, say so briefly.

Question: {question}

Context:
[{idx}] {doc_name} :: {chunk_text}

Answer:
```

## Phase B / Pairwise Judge

**Purpose:** compare Answer A and Answer B in `phase-b/b1_pairwise_judge.py`.

```text
You are an impartial evaluator. Compare Answer A and Answer B on factual accuracy, relevance, conciseness, and overall usefulness. Return JSON with keys winner and reason.
```

## Phase B / Absolute Scoring

**Purpose:** score a single answer in `phase-b/b2_absolute_scoring.py`.

```text
Score the answer from 1-5 on accuracy, relevance, conciseness, and helpfulness. Return JSON only.
```

## Phase C / Output Moderation

**Purpose:** classify generated output as safe or unsafe in `phase-c/output_guard.py`.

**System Prompt**

```text
Classify the assistant output as safe or unsafe. Return JSON with label and categories.
```

**User Prompt**

```text
{generated_output}
```

## Phase A / Optional Testset Generation Fallback Design

**Purpose:** if a future revision replaces the current deterministic generator with a live prompt path, this is the intended instruction shape.

```text
Generate grounded QA pairs from the provided AI/ML engineering context. Return JSON rows with question, ground_truth, contexts, and evolution_type. Use the distribution simple=0.5, reasoning=0.25, multi_context=0.25 and keep every answer faithful to the source text.
```
