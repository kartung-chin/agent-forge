"""LLM helpers with a deterministic mock fallback (no API key required)."""

from __future__ import annotations

import json
import os
import re
from typing import Any

from agent_factory.schema import Skill


def has_openai_key() -> bool:
    return bool(os.getenv("OPENAI_API_KEY") or os.getenv("AZURE_OPENAI_API_KEY"))


def _extract_json(text: str) -> dict[str, Any]:
    text = text.strip()
    try:
        data = json.loads(text)
        if isinstance(data, dict):
            return data
    except json.JSONDecodeError:
        pass
    match = re.search(r"\{[\s\S]*\}", text)
    if not match:
        raise ValueError("Model response did not contain JSON")
    data = json.loads(match.group(0))
    if not isinstance(data, dict):
        raise ValueError("JSON payload must be an object")
    return data


def chat_json(
    *,
    system: str,
    user: str,
    model: str = "gpt-4o-mini",
    temperature: float = 0.2,
) -> dict[str, Any]:
    """Call an LLM and parse a JSON object. Falls back to mock when no key."""
    if not has_openai_key():
        return mock_chat_json(system=system, user=user)

    from langchain_openai import ChatOpenAI
    from langchain_core.messages import HumanMessage, SystemMessage

    llm = ChatOpenAI(model=model, temperature=temperature)
    response = llm.invoke(
        [
            SystemMessage(content=system),
            HumanMessage(content=user),
        ]
    )
    content = response.content if isinstance(response.content, str) else str(response.content)
    return _extract_json(content)


def mock_chat_json(*, system: str, user: str) -> dict[str, Any]:
    """Heuristic mock so the factory is demoable without credentials."""
    lower_system = system.lower()
    lower_user = user.lower()

    if "orchestrator" in lower_system:
        skill_match = re.search(r"available skills:\s*(.+)", user, re.I | re.S)
        skills: list[str] = []
        if skill_match:
            block = skill_match.group(1)
            skills = re.findall(r"^-\s+([a-z0-9_-]+):", block, re.M)
        selected = skills[0] if skills else "general"
        for skill in skills:
            if skill.replace("-", " ") in lower_user or skill in lower_user:
                selected = skill
                break
        # Prefer research-ish skills for informational goals
        if any(w in lower_user for w in ("research", "summar", "find", "explain")):
            for skill in skills:
                if "research" in skill or "summar" in skill:
                    selected = skill
                    break
        done = "final_answer" in lower_user and "execution_result" in lower_user
        # Detect post-execution completion cue from the user payload
        if '"execution_result"' in user and "null" not in user.split('"execution_result"')[1][:40]:
            return {
                "decision": "complete",
                "selected_skill": selected,
                "rationale": "Execution completed successfully; assembling final answer.",
            }
        if done:
            return {
                "decision": "complete",
                "selected_skill": selected,
                "rationale": "Goal appears satisfied.",
            }
        return {
            "decision": "propose",
            "selected_skill": selected,
            "rationale": f"Route goal to skill '{selected}'.",
        }

    if "proposer" in lower_system:
        skill_name = "skill"
        m = re.search(r"skill:\s*([a-z0-9_-]+)", system, re.I)
        if m:
            skill_name = m.group(1)
        goal_m = re.search(r"goal:\s*(.+)", user, re.I)
        goal = goal_m.group(1).strip()[:200] if goal_m else "complete the task"
        return {
            "action": f"Apply {skill_name} to address the goal",
            "plan": [
                "Interpret the goal against skill instructions",
                "Draft a concrete deliverable",
                "Check constraints before handoff",
            ],
            "deliverable_outline": f"Structured response for: {goal}",
            "tools_needed": [],
            "risks": ["Mock mode — replace with a live LLM for production quality"],
        }

    if "verifier" in lower_system:
        # Reject once if feedback loop requested via propose_attempts == 0 and retry available
        if "propose attempt: 0" in lower_user and "max retries" in lower_user:
            return {
                "approved": False,
                "score": 0.55,
                "issues": ["Proposal is too vague — expand the deliverable outline."],
                "suggestions": ["Add concrete sections and cite skill success criteria."],
            }
        return {
            "approved": True,
            "score": 0.88,
            "issues": [],
            "suggestions": ["Proceed to execution."],
        }

    if "executor" in lower_system:
        goal_m = re.search(r"goal:\s*(.+)", user, re.I)
        goal = goal_m.group(1).strip()[:240] if goal_m else "the requested goal"
        return {
            "status": "success",
            "output": (
                f"[mock execution] Completed work for: {goal}. "
                "Connect OPENAI_API_KEY for live model generation."
            ),
            "artifacts": [],
        }

    return {"status": "ok", "note": "Unhandled mock prompt", "system_hint": system[:80]}


def skill_catalog_text(skills: dict[str, Skill]) -> str:
    lines = ["Available skills:"]
    for skill in skills.values():
        lines.append(f"- {skill.name}: {skill.description}")
    return "\n".join(lines)
