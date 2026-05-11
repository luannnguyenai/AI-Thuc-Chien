import importlib.util

import pytest

from langgraph_agent_lab.graph import build_graph
from langgraph_agent_lab.persistence import build_checkpointer
from langgraph_agent_lab.state import Route, Scenario, initial_state

pytestmark = pytest.mark.skipif(
    importlib.util.find_spec("langgraph") is None,
    reason="langgraph not installed",
)


def test_memory_checkpointer_state_recovery() -> None:
    cp = build_checkpointer("memory")
    graph = build_graph(checkpointer=cp)
    scenario = Scenario(
        id="persist",
        query="How do I reset my password?",
        expected_route=Route.SIMPLE,
    )
    state = initial_state(scenario)
    config = {"configurable": {"thread_id": state["thread_id"]}}
    result = graph.invoke(state, config=config)
    assert result["route"] == "simple"
    assert result.get("final_answer")
    saved = graph.get_state(config)
    assert saved.values["route"] == "simple"


def test_memory_checkpointer_state_history() -> None:
    cp = build_checkpointer("memory")
    graph = build_graph(checkpointer=cp)
    scenario = Scenario(
        id="history",
        query="Please lookup order status for order 12345",
        expected_route=Route.TOOL,
    )
    state = initial_state(scenario)
    config = {"configurable": {"thread_id": state["thread_id"]}}
    graph.invoke(state, config=config)
    history = list(graph.get_state_history(config))
    assert history
    assert history[0].values["thread_id"] == state["thread_id"]


def test_none_checkpointer() -> None:
    cp = build_checkpointer("none")
    assert cp is None
