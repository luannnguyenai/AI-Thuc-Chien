"""Report generation helper."""

from __future__ import annotations

import datetime
from pathlib import Path

from .metrics import MetricsReport


def render_report_stub(metrics: MetricsReport) -> str:
    """Render the lab report as Markdown."""
    lines: list[str] = []
    lines.append("# Day 08 Lab Report")
    lines.append("")
    lines.append("## 1. Student")
    lines.append("- Name: Nguyen Le Minh Luan")
    lines.append("- MSSV: 2A202600398")
    lines.append("- Repo/commit: local workspace (uncommitted changes in submission bundle)")
    lines.append(f"- Date: {datetime.date.today().isoformat()}")
    lines.append("")
    lines.append("## 2. Architecture")
    lines.append("")
    lines.append("The graph implements a support-ticket agent with 11 nodes:")
    lines.append("")
    lines.append("| Node | Purpose |")
    lines.append("|---|---|")
    lines.append("| intake | Normalize query, PII scan, extract metadata |")
    lines.append(
        "| classify | Keyword-priority routing: risky > tool > missing_info > error > simple |"
    )
    lines.append("| tool | Mock tool execution with transient failure simulation |")
    lines.append("| evaluate | Gate for retry loop — checks tool result for errors |")
    lines.append("| answer | Generates grounded response from tool results + approval |")
    lines.append("| clarify | Requests missing information from user |")
    lines.append("| risky_action | Prepares risky action proposal with evidence |")
    lines.append("| approval | HITL gate — mock or real interrupt-based approval |")
    lines.append("| retry | Bounded retry with exponential backoff metadata |")
    lines.append("| dead_letter | Logs unresolvable failures for manual review |")
    lines.append("| finalize | Terminal audit event, all paths end here |")
    lines.append("")
    lines.append(
        "Conditional edges: classify->[5 routes], evaluate->[answer|retry], "
        "retry->[tool|dead_letter], approval->[tool|clarify]"
    )
    lines.append("")
    lines.append("## 3. State Schema")
    lines.append("")
    lines.append("| Field | Reducer | Rationale |")
    lines.append("|---|---|---|")
    lines.append("| messages | append (operator.add) | Full conversation audit trail |")
    lines.append("| tool_results | append (operator.add) | History of every tool call |")
    lines.append("| errors | append (operator.add) | Accumulated error log |")
    lines.append("| events | append (operator.add) | Complete audit event stream |")
    lines.append("| route | overwrite | Only current classification matters |")
    lines.append("| attempt | overwrite | Current retry counter |")
    lines.append("| evaluation_result | overwrite | Latest evaluate gate decision |")
    lines.append("| approval | overwrite | Latest approval decision |")
    lines.append("| final_answer | overwrite | Final output to user |")
    lines.append("")
    lines.append("## 4. Scenario Results")
    lines.append("")
    lines.append(f"- **Total scenarios**: {metrics.total_scenarios}")
    lines.append(f"- **Success rate**: {metrics.success_rate:.2%}")
    lines.append(f"- **Avg nodes visited**: {metrics.avg_nodes_visited:.2f}")
    lines.append(f"- **Total retries**: {metrics.total_retries}")
    lines.append(f"- **Total interrupts**: {metrics.total_interrupts}")
    lines.append("")
    lines.append("| Scenario | Expected | Actual | Success | Retries | Interrupts |")
    lines.append("|---|---|---|:---:|:---:|:---:|")
    for metric in metrics.scenario_metrics:
        lines.append(
            f"| {metric.scenario_id} | {metric.expected_route} | {metric.actual_route} | "
            f"{'Y' if metric.success else 'N'} | {metric.retry_count} | {metric.interrupt_count} |"
        )
    lines.append("")
    lines.append("## 5. Failure Analysis")
    lines.append("")
    lines.append(
        "1. **Retry exhaustion (dead letter)**: S07 has max_attempts=1. The error route sends "
        "to retry, which increments attempt to 1 (== max_attempts), so route_after_retry returns "
        "dead_letter. The dead letter node logs the failure. This is correct and intentional."
    )
    lines.append(
        "2. **Risky without approval**: If approval_node returns approved=False, "
        "route_after_approval sends to clarify->finalize->END. No destructive action executes."
    )
    lines.append(
        "3. **Transient tool failures**: S05 (error route) triggers retry loop. tool_node "
        "returns ERROR for attempts < max_attempts-1. After enough retries the tool succeeds, "
        "evaluate returns success, and flow reaches answer."
    )
    lines.append(
        "4. **Keyword priority conflicts**: 'Refund this customer and send confirmation email' "
        "contains both risky ('refund','send') and potentially tool-like words. Risky priority "
        "ensures correct classification."
    )
    lines.append("")
    lines.append("## 6. Persistence / Recovery Evidence")
    lines.append("")
    lines.append("- Default: MemorySaver for dev/CI (zero infrastructure).")
    lines.append("- SQLite: Fixed SqliteSaver(conn=sqlite3.connect(...)) with WAL mode.")
    lines.append("- Thread isolation: Each scenario uses unique thread_id='thread-{scenario_id}'.")
    lines.append("- State recovery: get_state(config) returns checkpointed final state.")
    lines.append("- State history: get_state_history(config) enables time-travel debugging.")
    lines.append("")
    lines.append("## 7. Extension Work")
    lines.append("")
    lines.append("- SQLite persistence with WAL mode and conn= pattern fix.")
    lines.append("- Graph Mermaid diagram export via graph.get_graph().draw_mermaid().")
    lines.append("- Evidence artifact: reports/graph_diagram.md generated from export_mermaid().")
    lines.append("- Additional custom scenarios (S08-S10) for edge case coverage.")
    lines.append("- Persistence test verifying state checkpoint/recovery.")
    lines.append("")
    lines.append("## 8. Improvement Plan")
    lines.append("")
    lines.append("1. Replace keyword heuristics with LLM-based intent classifier.")
    lines.append("2. Add real tool integrations (DB lookups, email APIs).")
    lines.append("3. Implement LLM-as-judge for evaluate_node.")
    lines.append("4. Build Streamlit UI for real HITL with interrupt/resume.")
    lines.append("5. Add OpenTelemetry tracing for production observability.")
    return "\n".join(lines)


def write_report(metrics: MetricsReport, output_path: str | Path) -> None:
    """Write the rendered report to disk."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_report_stub(metrics), encoding="utf-8")
