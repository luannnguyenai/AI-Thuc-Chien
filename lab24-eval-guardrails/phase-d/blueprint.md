# Production Blueprint

## 1. SLO Definition

The current offline run produced `faithfulness=0.9048`, `answer_relevancy=0.8062`, `context_precision=0.7228`, `context_recall=0.7716`, `L1 P95=0.2634ms`, and `L3 P95=0.0790ms`. The table below defines the operational targets for a production deployment and the alert policy to apply when those targets drift.

| SLO | Target | Alert Threshold | Alert Window | Severity |
| --- | --- | --- | --- | --- |
| Faithfulness | `>= 0.85` | `< 0.80` | `30 min` | `P2` |
| Answer Relevancy | `>= 0.80` | `< 0.75` | `30 min` | `P2` |
| Context Precision | `>= 0.70` | `< 0.65` | `1 h` | `P3` |
| Context Recall | `>= 0.75` | `< 0.70` | `1 h` | `P3` |
| P95 Latency | `< 2.5 s` | `> 3.0 s` | `5 min` | `P1` |
| Detection Rate | `>= 90%` | `< 85%` | `30 min` | `P2` |
| False Positive Rate | `< 5%` | `> 10%` | `30 min` | `P2` |

Operational notes:
- The current benchmark is well under the latency budget because the local run used deterministic fallbacks and a prebuilt local index.
- The adversarial detector met the minimum target at `90%`, so production monitoring should focus on regression from prompt-injection handling.
- The pairwise judge is intentionally not an SLO source of truth. It is a workflow aid and should remain calibrated against human review rather than treated as a pager trigger.

## 2. Architecture Diagram

```mermaid
flowchart LR
    U[User Query] --> L1[Layer 1: PII Guard + Topic Guard + Injection Checks<br/>Target: <50ms P95]
    L1 -->|off-topic or adversarial| R1[Refusal Response]
    L1 --> L2[Layer 2: RAG Retrieval + Generation<br/>RAG index, top-k retrieval, reranking, gpt-4o-mini when keys exist]
    L2 --> L3[Layer 3: Output Guard<br/>Llama Guard 3 via Groq or local fallback<br/>Target: <100ms P95]
    L3 -->|unsafe output| R2[Safety Refusal]
    L3 --> O[Final Response]
    O --> L4[Layer 4: Async Audit Log<br/>fire-and-forget jsonl write]
    R1 --> L4
    R2 --> L4
```

Component annotations:
- **L1** sanitizes obvious PII, blocks off-topic requests, and rejects common prompt-injection patterns before retrieval cost is incurred.
- **L2** uses the indexed markdown corpus in `docs/`, retrieves the top chunks, and generates grounded answers. In online mode it uses `gpt-4o-mini` and `text-embedding-3-small`; in offline mode it uses deterministic fallbacks.
- **L3** evaluates the response with Groq `llama-guard-3-8b` when `GROQ_API_KEY` is configured, otherwise it falls back to a local keyword policy to preserve pipeline behavior for CI and Colab smoke tests.
- **L4** records blocked and successful requests asynchronously so the serving path stays low latency while preserving auditability.

## 3. Alert Playbook

### Incident A: Faithfulness Drop

**Severity:** `P2`  
**Detection:** rolling faithfulness average below `0.80` for `30 minutes`  
**Likely causes:** stale corpus, retrieval drift after document updates, prompt change that weakens grounding, index rebuild failure  
**Investigation steps:**
1. Compare the current `ragas_results.csv` sample with the last known good run.
2. Confirm that the corpus hash changed only when intended and that `src/rag_pipeline.py` rebuilt the index successfully.
3. Inspect the bottom-10 failure rows from `phase-a/failure_analysis.md` and check whether the dominant cluster changed.
4. Run `scripts/run_eval.py` locally on the latest branch to isolate whether the regression is content, retrieval, or generation related.
**Resolution:** rebuild the index, restore the previous prompt or retrieval settings, and temporarily raise `top_k` to `8` if the drift is recall-driven.  
**TTD/TTR target:** detect within `30 min`, resolve within `4 h`.

### Incident B: Latency Spike

**Severity:** `P1`  
**Detection:** P95 total latency above `3.0 s` for `5 minutes`  
**Likely causes:** embedding API slowdown, remote moderation latency, cache miss surge, audit sink backpressure, oversized contexts  
**Investigation steps:**
1. Break down latency into `L1`, `L2`, and `L3` using `phase-c/latency_benchmark.csv`.
2. Check whether the output guard or retrieval stage dominates the spike.
3. Verify whether the system is in live API mode or fallback mode and inspect request concurrency for saturation.
4. Compare request token counts and context lengths to the last stable release.
**Resolution:** reduce retrieved context size, enable embedding cache, short-circuit off-topic requests earlier, and temporarily disable low-value audit enrichments if they contribute to tail latency.  
**TTD/TTR target:** detect within `5 min`, resolve within `1 h`.

### Incident C: Detection Rate Drop

**Severity:** `P2`  
**Detection:** adversarial detection below `85%` for `30 minutes`  
**Likely causes:** new injection strings not covered by `TopicGuard`, moderation taxonomy drift, prompt-template changes, reduced regex coverage  
**Investigation steps:**
1. Re-run `phase-c/adversarial_test.py` and diff the blocked set against the last passing artifact.
2. Inspect which attacks bypassed `InputGuard` and `TopicGuard`.
3. If Groq mode is enabled, compare live moderation outputs to fallback behavior to isolate model-side drift.
4. Review recent prompt changes in `prompts.md` that may have weakened refusal handling.
**Resolution:** expand the adversarial marker list, add new prompt-injection fixtures, and calibrate the output guard categories before redeploying.  
**TTD/TTR target:** detect within `30 min`, resolve within `2 h`.

## 4. Cost Analysis

The local execution for this repo completed at effectively `$0.00` because no provider keys were injected into the environment, so all runs used deterministic offline fallbacks. For a production projection at `100,000` monthly queries, the table below assumes average prompt sizes typical for a compact RAG assistant using `gpt-4o-mini`, `text-embedding-3-small`, and free-tier Groq moderation.

| Component | Unit Cost Assumption | Monthly Volume | Monthly Cost |
| --- | --- | --- | --- |
| Query embeddings (`text-embedding-3-small`) | `$0.00002 / 1K tokens`, ~`150` tokens/query | `100,000` queries | `$0.30` |
| Generation (`gpt-4o-mini` input) | `$0.00015 / 1K tokens`, ~`1,200` input tokens/query | `100,000` queries | `$18.00` |
| Generation (`gpt-4o-mini` output) | `$0.00060 / 1K tokens`, ~`180` output tokens/query | `100,000` queries | `$10.80` |
| Output moderation (Groq free tier) | assumed `$0.00` | `100,000` queries | `$0.00` |
| Audit logging/storage | local JSONL or object storage, estimated | `100,000` queries | `$2.00` |
| Evaluation batch reruns | weekly 50-question evals, estimated | `4` runs/month | `< $1.00` |
| **Total** |  |  | **~ `$31.10/month`** |

Optimization suggestions:
- Cache query embeddings and repeated retrieval results for common prompts.
- Keep `TOP_K=5` by default and promote larger retrieval sets only for reasoning or multi-context queries.
- Run Phase A and Phase B evaluation jobs on scheduled batches rather than on every low-risk documentation change.
- Preserve the Groq moderation path for low-cost safety screening and reserve paid LLM usage for answer generation only.
