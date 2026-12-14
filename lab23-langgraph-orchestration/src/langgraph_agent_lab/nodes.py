"""Node implementations for the LangGraph workflow."""

from __future__ import annotations

import re

from .state import AgentState, ApprovalDecision, Route, make_event

EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b")
PHONE_PATTERN = re.compile(r"\b\d{3}[-.]?\d{3}[-.]?\d{4}\b")
RISKY_ACTION_TERMS = {"refund", "delete", "send", "cancel", "remove", "revoke"}


def intake_node(state: AgentState) -> dict:
    """Normalize the incoming query and emit intake events."""
    stripped = str(state.get("query", "")).strip()
    events = []
    pii_matches = []
    if EMAIL_PATTERN.search(stripped):
        pii_matches.append("email")
    if PHONE_PATTERN.search(stripped):
        pii_matches.append("phone")
    if pii_matches:
        events.append(
            make_event(
                "intake",
                "warning",
                "potential PII detected",
                pii_types=pii_matches,
            )
        )
    events.append(
        make_event(
            "intake",
            "completed",
            "query normalized",
            word_count=len(stripped.split()),
        )
    )
    return {
        "query": stripped,
        "messages": [f"intake:{stripped[:50]}"],
        "events": events,
    }


def classify_node(state: AgentState) -> dict:
    """Classify the query into a route using keyword priority."""
    query_lower = str(state.get("query", "")).lower()
    clean_words = [re.sub(r"[^\w]", "", word) for word in query_lower.split()]
    clean_words = [word for word in clean_words if word]
    word_set = set(clean_words)

    risky_kw = {"refund", "delete", "send", "cancel", "remove", "revoke"}
    tool_kw = {"status", "order", "lookup", "check", "track", "find", "search"}
    error_kw = {"timeout", "fail", "failure", "error", "crash", "unavailable"}
    vague_pronouns = {"it", "this", "that"}

    route = Route.SIMPLE
    risk = "low"
    if word_set & risky_kw:
        route = Route.RISKY
        risk = "high"
    elif word_set & tool_kw:
        route = Route.TOOL
        risk = "low"
    elif len(clean_words) < 5 and word_set & vague_pronouns:
        route = Route.MISSING_INFO
        risk = "low"
    elif word_set & error_kw:
        route = Route.ERROR
        risk = "medium"

    return {
        "route": route.value,
        "risk_level": risk,
        "events": [make_event("classify", "completed", f"route={route.value}")],
    }


def ask_clarification_node(state: AgentState) -> dict:
    """Request more details for vague queries."""
    question = (
        "Could you provide more details? Your query "
        f"'{str(state.get('query', ''))[:60]}' is too vague to process safely."
    )
    return {
        "pending_question": question,
        "final_answer": question,
        "events": [make_event("clarify", "completed", "missing info requested")],
    }


def tool_node(state: AgentState) -> dict:
    """Simulate a tool execution with transient failures on error routes."""
    attempt = int(state.get("attempt", 0))
    max_att = int(state.get("max_attempts", 3))
    sid = str(state.get("scenario_id", "unknown"))
    if state.get("route") == Route.ERROR.value and attempt < max_att - 1:
        result = f"ERROR: transient failure on attempt={attempt} scenario={sid}"
    else:
        result = f"RESULT: tool executed successfully for scenario={sid}"
    return {
        "tool_results": [result],
        "events": [make_event("tool", "completed", f"attempt={attempt}", scenario_id=sid)],
    }


def risky_action_node(state: AgentState) -> dict:
    """Prepare a human-reviewable description of the risky action."""
    query = str(state.get("query", ""))
    action_words = [
        word
        for word in query.lower().split()
        if re.sub(r"[^\w]", "", word) in RISKY_ACTION_TERMS
    ]
    proposed = (
        "Proposed risky action: "
        f"{', '.join(action_words) or 'unknown action'}"
        f" — requires human approval. Query: {query[:80]}"
    )
    return {
        "proposed_action": proposed,
        "events": [
            make_event(
                "risky_action",
                "pending_approval",
                "risky action prepared",
                risk_level=state.get("risk_level", "high"),
            )
        ],
    }


def approval_node(state: AgentState) -> dict:
    """Obtain a human approval decision or use a mock auto-approval."""
    import os

    if os.getenv("LANGGRAPH_INTERRUPT", "").lower() == "true":
        from langgraph.types import interrupt

        value = interrupt(
            {
                "proposed_action": state.get("proposed_action"),
                "risk_level": state.get("risk_level"),
            }
        )
        if isinstance(value, dict):
            decision = ApprovalDecision(**value)
        else:
            decision = ApprovalDecision(approved=bool(value))
    else:
        decision = ApprovalDecision(approved=True, comment="mock auto-approval for lab")
    return {
        "approval": decision.model_dump(),
        "events": [make_event("approval", "completed", f"approved={decision.approved}")],
    }


def retry_or_fallback_node(state: AgentState) -> dict:
    """Increment retry state and attach exponential backoff metadata."""
    attempt = int(state.get("attempt", 0)) + 1
    backoff_ms = min(1000 * (2**attempt), 30000)
    return {
        "attempt": attempt,
        "errors": [f"retry attempt={attempt}"],
        "events": [
            make_event(
                "retry",
                "completed",
                f"retry attempt={attempt}",
                backoff_ms=backoff_ms,
            )
        ],
    }


def answer_node(state: AgentState) -> dict:
    """Generate the final user-facing answer from the accumulated state."""
    tool_results = state.get("tool_results", [])
    approval = state.get("approval")
    if tool_results:
        answer = f"Based on tool results: {tool_results[-1]}"
    elif state.get("pending_question"):
        answer = str(state["pending_question"])
    else:
        answer = f"Here is the answer to your query: {str(state.get('query', ''))[:100]}"
    if approval:
        answer += f" [Approval: {'granted' if approval.get('approved') else 'denied'}]"
    return {
        "final_answer": answer,
        "events": [make_event("answer", "completed", "answer generated")],
    }


def evaluate_node(state: AgentState) -> dict:
    """Evaluate the latest tool result to drive the retry loop."""
    results = state.get("tool_results", [])
    latest = results[-1] if results else ""
    if latest.startswith("ERROR"):
        return {
            "evaluation_result": "needs_retry",
            "events": [make_event("evaluate", "completed", "tool failed, needs retry")],
        }
    return {
        "evaluation_result": "success",
        "events": [make_event("evaluate", "completed", "tool result OK")],
    }


def dead_letter_node(state: AgentState) -> dict:
    """Produce a terminal dead-letter response after retry exhaustion."""
    sid = str(state.get("scenario_id", "unknown"))
    attempt = state.get("attempt", 0)
    return {
        "final_answer": (
            f"DEAD LETTER: Request {sid} failed after {attempt} attempts. "
            "Logged for manual review."
        ),
        "events": [
            make_event(
                "dead_letter",
                "completed",
                f"max retries exhausted scenario={sid} attempt={attempt}",
            )
        ],
    }


def finalize_node(state: AgentState) -> dict:
    """Emit the terminal workflow event."""
    return {"events": [make_event("finalize", "completed", "workflow finished")]}
