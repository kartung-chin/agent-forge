"""Shared LangGraph agent state."""

from __future__ import annotations

import operator
from typing import Annotated, Any, Literal, TypedDict


Phase = Literal[
    "orchestrate",
    "propose",
    "verify",
    "execute",
    "done",
    "failed",
]


class TraceEvent(TypedDict, total=False):
    step: int
    node: str
    summary: str
    detail: dict[str, Any]


class AgentState(TypedDict, total=False):
    goal: str
    context: dict[str, Any]
    selected_skill: str | None
    proposal: dict[str, Any] | None
    verification: dict[str, Any] | None
    execution_result: dict[str, Any] | None
    feedback: str | None
    phase: Phase
    iteration: int
    propose_attempts: int
    max_iterations: int
    final_answer: str | None
    error: str | None
    trace: Annotated[list[TraceEvent], operator.add]
