# Day 08 Lab Report

## 1. Student
- Name: Nguyen Le Minh Luan
- MSSV: 2A202600398
- Date: 2026-05-11

## 2. Architecture

The graph implements a support-ticket agent with 11 nodes:

| Node | Purpose |
|---|---|
| intake | Normalize query, PII scan, extract metadata |
| classify | Keyword-priority routing: risky > tool > missing_info > error > simple |
| tool | Mock tool execution with transient failure simulation |
| evaluate | Gate for retry loop — checks tool result for errors |
| answer | Generates grounded response from tool results + approval |
| clarify | Requests missing information from user |
| risky_action | Prepares risky action proposal with evidence |
| approval | HITL gate — mock or real interrupt-based approval |
| retry | Bounded retry with exponential backoff metadata |
| dead_letter | Logs unresolvable failures for manual review |
| finalize | Terminal audit event, all paths end here |

Conditional edges: classify->[5 routes], evaluate->[answer|retry], retry->[tool|dead_letter], approval->[tool|clarify]

## 3. State Schema

| Field | Reducer | Rationale |
|---|---|---|
| messages | append (operator.add) | Full conversation audit trail |
| tool_results | append (operator.add) | History of every tool call |
| errors | append (operator.add) | Accumulated error log |
| events | append (operator.add) | Complete audit event stream |
| route | overwrite | Only current classification matters |
| attempt | overwrite | Current retry counter |
| evaluation_result | overwrite | Latest evaluate gate decision |
| approval | overwrite | Latest approval decision |
| final_answer | overwrite | Final output to user |

## 4. Scenario Results

- **Total scenarios**: 10
- **Success rate**: 100.00%
- **Avg nodes visited**: 5.60
- **Total retries**: 5
- **Total interrupts**: 3

| Scenario | Expected | Actual | Success | Retries | Interrupts |
|---|---|---|:---:|:---:|:---:|
| S01_simple | simple | simple | Y | 0 | 0 |
| S02_tool | tool | tool | Y | 0 | 0 |
| S03_missing | missing_info | missing_info | Y | 0 | 0 |
| S04_risky | risky | risky | Y | 0 | 1 |
| S05_error | error | error | Y | 2 | 0 |
| S06_delete | risky | risky | Y | 0 | 1 |
| S07_dead_letter | error | error | Y | 1 | 0 |
| S08_cancel | risky | risky | Y | 0 | 1 |
| S09_track | tool | tool | Y | 0 | 0 |
| S10_crash | error | error | Y | 2 | 0 |

## 5. Failure Analysis

1. **Retry exhaustion (dead letter)**: S07 has max_attempts=1. The error route sends to retry, which increments attempt to 1 (== max_attempts), so route_after_retry returns dead_letter. The dead letter node logs the failure. This is correct and intentional.
2. **Risky without approval**: If approval_node returns approved=False, route_after_approval sends to clarify->finalize->END. No destructive action executes.
3. **Transient tool failures**: S05 (error route) triggers retry loop. tool_node returns ERROR for attempts < max_attempts-1. After enough retries the tool succeeds, evaluate returns success, and flow reaches answer.
4. **Keyword priority conflicts**: 'Refund this customer and send confirmation email' contains both risky ('refund','send') and potentially tool-like words. Risky priority ensures correct classification.

## 6. Persistence / Recovery Evidence

- Default: MemorySaver for dev/CI (zero infrastructure).
- SQLite: Fixed SqliteSaver(conn=sqlite3.connect(...)) with WAL mode.
- Thread isolation: Each scenario uses unique thread_id='thread-{scenario_id}'.
- State recovery: get_state(config) returns checkpointed final state.
- State history: get_state_history(config) enables time-travel debugging.

## 7. Extension Work

- SQLite persistence with WAL mode and conn= pattern fix.
- Graph Mermaid diagram export via graph.get_graph().draw_mermaid().
- Evidence artifact: reports/graph_diagram.md generated from export_mermaid().
- Additional custom scenarios (S08-S10) for edge case coverage.
- Persistence test verifying state checkpoint/recovery.

## 8. Improvement Plan

1. Replace keyword heuristics with LLM-based intent classifier.
2. Add real tool integrations (DB lookups, email APIs).
3. Implement LLM-as-judge for evaluate_node.
4. Build Streamlit UI for real HITL with interrupt/resume.
5. Add OpenTelemetry tracing for production observability.
