"""Routing functions for conditional edges."""

from __future__ import annotations

from typing import Literal

from .state import AgentState, Route


def route_after_classify(
    state: AgentState,
) -> Literal["answer", "tool", "clarify", "risky_action", "retry"]:
    """Map the classified route to the next node."""
    route = state.get("route", "")
    if route == Route.TOOL.value:
        return "tool"
    if route == Route.MISSING_INFO.value:
        return "clarify"
    if route == Route.RISKY.value:
        return "risky_action"
    if route == Route.ERROR.value:
        return "retry"
    return "answer"


def route_after_retry(state: AgentState) -> Literal["tool", "dead_letter"]:
    """Stop retrying once the configured limit has been reached."""
    if int(state.get("attempt", 0)) >= int(state.get("max_attempts", 3)):
        return "dead_letter"
    return "tool"


def route_after_evaluate(state: AgentState) -> Literal["retry", "answer"]:
    """Retry only when the evaluation explicitly requests it."""
    if state.get("evaluation_result") == "needs_retry":
        return "retry"
    return "answer"


def route_after_approval(state: AgentState) -> Literal["tool", "clarify"]:
    """Proceed only when approval is granted."""
    approval = state.get("approval") or {}
    return "tool" if approval.get("approved") else "clarify"
