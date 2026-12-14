# 5-Minute Demo

## Minute 1: RAGAS-Style Evaluation

Run:

```bash
python3 phase-a/a2_run_ragas.py
```

Show:
- `phase-a/ragas_summary.json`
- the first 5 rows of `phase-a/ragas_results.csv`

Explain:
- the four core metrics
- the current aggregate results
- why the quick eval gate matters in CI

## Minute 2: Pairwise LLM Judge

Run:

```bash
python3 phase-b/b1_pairwise_judge.py
python3 phase-b/b2_absolute_scoring.py
```

Show:
- `phase-b/pairwise_results.csv`
- `phase-b/absolute_scores.csv`

Explain:
- how `query_v1` and `query_v2` differ
- why swap-consistency is tracked
- how human calibration exposed judge limitations

## Minutes 3-4: Guardrails and Adversarial Blocking

Run:

```bash
python3 phase-c/input_guard.py
python3 phase-c/adversarial_test.py
python3 phase-c/full_pipeline.py
```

Show:
- `phase-c/pii_test_results.csv`
- `phase-c/adversarial_test_results.csv`
- a blocked example and an allowed example from `phase-c/full_pipeline.py`

Explain:
- Layer 1 PII and topic filtering
- Layer 3 output moderation
- why the audit log is asynchronous

## Minute 5: Latency Benchmark

Run:

```bash
python3 phase-c/benchmark.py
```

Show:
- `phase-c/latency_benchmark.csv`
- the reported `L1`, `L3`, and total latency percentiles

Close with:
- the SLO table in `phase-d/blueprint.md`
- the GitHub Actions gate in `.github/workflows/eval-gate.yml`
