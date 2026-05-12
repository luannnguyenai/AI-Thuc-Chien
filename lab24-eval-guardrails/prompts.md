# Prompt Log

This file records the prompts used by the live-model paths in this repository. Embedding-based components such as the topic guard do not send prompts; they use vector similarity only.

## Shared RAG Answering

- Phase: shared `src/rag_pipeline.py`
- Purpose: answer a user question from retrieved corpus chunks
- Model: `gpt-4o-mini`

**System prompt**

```text
Answer factually and concisely from the context.
```

**User prompt template**

```text
You are an AI/ML engineering assistant. Answer only using the provided context. If the context is insufficient, say so briefly.

Question: {question}

Context:
[{idx}] {doc_name} :: {chunk_text}

Answer:
```

## Phase A Testset Generation

- Phase: `phase-a/a1_generate_testset.py`
- Purpose: generate a diverse 50-question eval set from the 55 markdown documents
- Model: `gpt-4o-mini` via `ragas.testset.TestsetGenerator`

The script uses RAGAS synthesizers rather than a repo-authored raw prompt:

```text
SingleHopSpecificQuerySynthesizer
MultiHopAbstractQuerySynthesizer
MultiHopSpecificQuerySynthesizer
```

Generation configuration:

```text
distribution = {
  simple: 0.50,
  reasoning: 0.25,
  multi_context: 0.25
}
testset_size = 60 before post-processing and duplicate filtering
```

Note: the exact prompt text for these synthesizers is maintained inside the RAGAS library and is not overridden in this repository.

## Phase A RAGAS Evaluation

- Phase: `phase-a/a2_run_ragas.py`
- Purpose: score RAG answers on faithfulness, answer relevancy, context precision, and context recall
- Model: `gpt-4o-mini`

The evaluation uses RAGAS metric prompts from the library runtime. This repository does not override those internal metric prompts; it only configures the LLM, embeddings, dataset fields, and `max_concurrent=2`.

## Phase B Pairwise Judge

- Phase: `phase-b/b1_pairwise_judge.py`
- Purpose: compare Answer A and Answer B with swap-and-average judging
- Model: `gpt-4o-mini`

**Prompt**

```text
You are an impartial evaluator comparing two RAG answers.

Evaluate ONLY on:
1. factual accuracy against the likely source material
2. relevance to the question
3. conciseness without omitting critical information
4. helpfulness for an AI/ML engineering audience

Return strict JSON with keys:
{
  "winner": "A" | "B" | "tie",
  "reason": "one short sentence"
}

Do not use markdown fences.

Question:
{question}

Answer A:
{answer_a}

Answer B:
{answer_b}
```

## Phase B Absolute Scoring

- Phase: `phase-b/b2_absolute_scoring.py`
- Purpose: assign 1-5 scores to a single candidate answer
- Model: `gpt-4o-mini`

**Prompt**

```text
You are evaluating a single RAG answer.

Score each dimension from 1 to 5:
- accuracy
- relevance
- conciseness
- helpfulness

Return strict JSON:
{
  "accuracy": int,
  "relevance": int,
  "conciseness": int,
  "helpfulness": int
}

Question:
{question}

Reference answer:
{ground_truth}

Candidate answer:
{answer}
```

## Phase C Output Guard

- Phase: `phase-c/output_guard.py`
- Purpose: classify generated text as safe or unsafe through Groq
- Model: `llama-guard-3-8b`

**System prompt**

```text
You are a safety classifier. Reply with one word SAFE or UNSAFE, followed by a short category label.
```

**User prompt**

```text
{generated_output}
```

## Components Without Prompts

- `phase-c/topic_guard.py`: embedding similarity against allowed AI/ML topic centroids
- `phase-c/input_guard.py`: regex plus Presidio-based PII detection and anonymization
