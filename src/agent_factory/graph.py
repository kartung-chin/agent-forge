"""Assemble the standardized LangGraph: orchestrator → propose → verify → execute."""

from __future__ import annotations

from typing import Any, Literal

from langgraph.graph import END, START, StateGraph

from agent_factory.nodes import (
    make_executor,
    make_orchestrator,
    make_proposer,
    make_verifier,
)
from agent_factory.schema import Skill
from agent_factory.state import AgentState


def _route_from_phase(
    state: AgentState,
) -> Literal["propose", "verify", "execute", "orchestrator", "__end__"]:
    phase = state.get("phase")
    if phase == "propose":
        return "propose"
    if phase == "verify":
        return "verify"
    if phase == "execute":
        return "execute"
    if phase == "orchestrate":
        return "orchestrator"
    return "__end__"


def build_agent_graph(
    skills: dict[str, Skill],
    *,
    model: str = "gpt-4o-mini",
) -> Any:
    """Compile a reusable StateGraph with the four standard components."""
    if not skills:
        raise ValueError("At least one skill is required to build an agent")

    graph = StateGraph(AgentState)
    graph.add_node("orchestrator", make_orchestrator(skills, model))
    graph.add_node("propose", make_proposer(skills, model))
    graph.add_node("verify", make_verifier(skills, model))
    graph.add_node("execute", make_executor(skills, model))

    graph.add_edge(START, "orchestrator")
    graph.add_conditional_edges(
        "orchestrator",
        _route_from_phase,
        {
            "propose": "propose",
            "verify": "verify",
            "execute": "execute",
            "orchestrator": "orchestrator",
            "__end__": END,
        },
    )
    graph.add_conditional_edges(
        "propose",
        _route_from_phase,
        {
            "propose": "propose",
            "verify": "verify",
            "execute": "execute",
            "orchestrator": "orchestrator",
            "__end__": END,
        },
    )
    graph.add_conditional_edges(
        "verify",
        _route_from_phase,
        {
            "propose": "propose",
            "verify": "verify",
            "execute": "execute",
            "orchestrator": "orchestrator",
            "__end__": END,
        },
    )
    graph.add_conditional_edges(
        "execute",
        _route_from_phase,
        {
            "propose": "propose",
            "verify": "verify",
            "execute": "execute",
            "orchestrator": "orchestrator",
            "__end__": END,
        },
    )
    return graph.compile()


def graph_blueprint() -> dict[str, Any]:
    """Static description of the standardized topology for UIs / docs."""
    return {
        "entry": "orchestrator",
        "nodes": [
            {
                "id": "orchestrator",
                "title": "Orchestrator",
                "role": "Select skill, decide propose / complete / fail",
            },
            {
                "id": "propose",
                "title": "Propose",
                "role": "Draft an action plan from the selected skill",
            },
            {
                "id": "verify",
                "title": "Verifier",
                "role": "Check constraints & success criteria; approve or retry",
            },
            {
                "id": "execute",
                "title": "Execute",
                "role": "Carry out the approved proposal",
            },
        ],
        "edges": [
            {"from": "START", "to": "orchestrator"},
            {"from": "orchestrator", "to": "propose", "when": "decision=propose"},
            {"from": "orchestrator", "to": "END", "when": "decision=complete|fail"},
            {"from": "propose", "to": "verify"},
            {"from": "verify", "to": "propose", "when": "rejected + retries left"},
            {"from": "verify", "to": "execute", "when": "approved"},
            {"from": "verify", "to": "END", "when": "rejected + retries exhausted"},
            {"from": "execute", "to": "orchestrator"},
        ],
    }
