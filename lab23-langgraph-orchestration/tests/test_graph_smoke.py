import importlib.util
from pathlib import Path

import pytest

from langgraph_agent_lab.graph import build_graph
from langgraph_agent_lab.persistence import build_checkpointer
from langgraph_agent_lab.state import Route, Scenario, initial_state

pytestmark = pytest.mark.skipif(
    importlib.util.find_spec("langgraph") is None,
    reason="langgraph not installed in local environment",
)


@pytest.mark.parametrize(
    ("query", "expected_route"),
    [
        ("How do I reset my password?", Route.SIMPLE.value),
        ("Please lookup order status for order 123", Route.TOOL.value),
        ("Refund this customer", Route.RISKY.value),
    ],
)
def test_graph_runs_basic_routes(query: str, expected_route: str) -> None:
    graph = build_graph(checkpointer=build_checkpointer("memory"))
    scenario = Scenario(id="smoke", query=query, expected_route=Route(expected_route))
    state = initial_state(scenario)
    result = graph.invoke(state, config={"configurable": {"thread_id": state["thread_id"]}})
    assert result["route"] == expected_route
    assert result.get("final_answer") or result.get("pending_question")


@pytest.mark.parametrize(
    ("query", "expected_route"),
    [
        ("Can you fix it?", Route.MISSING_INFO.value),
        ("Timeout failure while processing", Route.ERROR.value),
        ("Delete customer account now", Route.RISKY.value),
        ("Cancel my subscription", Route.RISKY.value),
        ("Track my package", Route.TOOL.value),
    ],
)
def test_graph_runs_extended_routes(query: str, expected_route: str) -> None:
    graph = build_graph(checkpointer=build_checkpointer("memory"))
    scenario = Scenario(id="ext", query=query, expected_route=Route(expected_route))
    state = initial_state(scenario)
    result = graph.invoke(state, config={"configurable": {"thread_id": state["thread_id"]}})
    assert result["route"] == expected_route
    assert result.get("final_answer") or result.get("pending_question")


def test_export_mermaid_writes_diagram(tmp_path: Path) -> None:
    output_path = tmp_path / "graph_diagram.md"
    from langgraph_agent_lab.graph import export_mermaid

    mermaid = export_mermaid(str(output_path))
    content = output_path.read_text(encoding="utf-8")
    assert "graph TD;" in mermaid
    assert "intake" in mermaid
    assert "risky_action" in mermaid
    assert "retry" in mermaid
    assert "```mermaid" in content


def test_append_only_logging_fields_accumulate() -> None:
    graph = build_graph(checkpointer=build_checkpointer("memory"))
    scenario = Scenario(
        id="append-check",
        query="Timeout failure while processing request",
        expected_route=Route.ERROR,
    )
    state = initial_state(scenario)
    result = graph.invoke(state, config={"configurable": {"thread_id": state["thread_id"]}})

    events = result["events"]
    nodes = [event["node"] for event in events]

    assert len(events) >= 5
    assert nodes.count("retry") >= 2
    assert result["errors"] == ["retry attempt=1", "retry attempt=2"]
    assert len(result["tool_results"]) == 2
