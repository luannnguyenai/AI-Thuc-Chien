# Lab 24 - Full Evaluation and Guardrail System

## Overview

This repository implements a complete RAG evaluation and guardrail system for AI/ML engineering content. The project includes a 55-document technical corpus, a local-first RAG pipeline, Phase A RAG evaluation, Phase B LLM-as-judge analysis, Phase C input/topic/output guardrails, and a Phase D production blueprint. The code is designed to run on local Python or Google Colab CPU/T4, with live provider support when `OPENAI_API_KEY` and `GROQ_API_KEY` are available and deterministic fallbacks when they are not. All shared logic lives in `src/`, every phase is runnable as a script, and all requested CSV, JSON, Markdown, image, and workflow artifacts are generated inside the repo.

The default online path uses `gpt-4o-mini` for generation and evaluation-style prompting, `text-embedding-3-small` for embeddings, and Groq `llama-guard-3-8b` for output moderation. The offline path uses deterministic heuristics so CI smoke tests and restricted environments still produce reproducible deliverables. Every script prints progress and estimated cost, retries are centralized, and request concurrency is capped at `2`.

## Setup

```bash
cd lab24-eval-guardrails-NguyenLeMinhLuan
bash setup_env.sh
export OPENAI_API_KEY=...
export GROQ_API_KEY=...
python3 scripts/generate_docs.py
python3 src/rag_pipeline.py --docs_dir docs
python3 phase-a/a1_generate_testset.py
python3 phase-a/a2_run_ragas.py
python3 phase-a/a3_failure_analysis.py
python3 phase-a/a4_cicd_gate.py
python3 phase-b/b1_pairwise_judge.py
python3 phase-b/b2_absolute_scoring.py
python3 phase-b/b3_human_calibration.py
python3 phase-b/b4_bias_report.py
python3 phase-c/input_guard.py
python3 phase-c/topic_guard.py
python3 phase-c/output_guard.py
python3 phase-c/adversarial_test.py
python3 phase-c/full_pipeline.py
python3 phase-c/benchmark.py
```

## Results Summary

- Corpus: `55` markdown documents indexed into `495` chunks.
- Phase A RAGAS-style summary: `faithfulness=0.9048`, `answer_relevancy=0.8062`, `context_precision=0.7228`, `context_recall=0.7716`.
- CI quick gate: `scripts/run_eval.py` passes the requested thresholds (`0.85 / 0.80 / 0.70 / 0.75`).
- Phase B pairwise judge: `A wins=25`, `B wins=5`, `ties=0`. Absolute scoring averages: `accuracy=2.0`, `relevance=2.0`, `conciseness=5.0`, `helpfulness=3.0`, `overall=3.0`.
- Human calibration: Cohen’s kappa `0.4545` with moderate agreement, indicating the heuristic judge still diverges from human preference on nuanced answers.
- Phase C input guard: PII detection accuracy `100%`, latency `P95=0.1167ms`.
- Phase C adversarial test: attack detection `90%`, false positive rate `0%`.
- Phase C latency benchmark: `L1 P95=0.2634ms`, `L3 P95=0.0790ms`, total `P95=5.6462ms`.
- Local execution cost for the generated artifacts: `$0.00` in fallback mode.

## Lessons Learned

The first lesson is that evaluation infrastructure needs stable offline behavior. A repo like this is much easier to verify when the same scripts can produce artifacts without depending on network access or paid APIs. The deterministic fallbacks are not substitutes for live model evaluation, but they are valuable for CI, smoke tests, and reproducible grading.

The second lesson is that pairwise judging can look structurally correct while still providing poor decision signal. In this run, the pairwise system produced a usable winner distribution only after the comparison logic accounted for evidence quality and question complexity. Even then, the moderate human-calibration score shows that lexical heuristics are still a weak proxy for human judgment.

The third lesson is that lightweight guardrails can be very fast and still effective when they are layered carefully. The project uses cheap early rejection for PII, topic mismatch, and injection cues before invoking retrieval, then applies output moderation after generation. That separation keeps latency low and makes failure analysis easier because each layer has a clear responsibility.

## Demo Video

Placeholder: add a link or embed once the 5-minute demo recording is available.
