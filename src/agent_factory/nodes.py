"""Standard agent nodes: orchestrator, propose, verifier, execute."""

from __future__ import annotations

import json
from typing import Any, Callable

from agent_factory.llm import chat_json, skill_catalog_text
from agent_factory.schema import Skill
from agent_factory.state import AgentState


NodeFn = Callable[[AgentState], dict[str, Any]]


def _trace(node: str, summary: str, detail: dict[str, Any] | None = None) -> list[dict]:
    return [{"step": 0, "node": node, "summary": summary, "detail": detail or {}}]


def make_orchestrator(skills: dict[str, Skill], model: str) -> NodeFn:
    def orchestrator(state: AgentState) -> dict[str, Any]:
        iteration = int(state.get("iteration") or 0) + 1
        max_iterations = int(state.get("max_iterations") or 6)
        execution = state.get("execution_result")
        goal = state.get("goal") or ""

        if iteration > max_iterations:
            return {
                "phase": "failed",
                "error": f"Exceeded max iterations ({max_iterations})",
                "iteration": iteration,
                "trace": _trace(
                    "orchestrator",
                    "Stopped — max iterations exceeded",
                    {"iteration": iteration},
                ),
            }

        if execution and execution.get("status") == "success":
            answer = execution.get("output") or "Done."
            return {
                "phase": "done",
                "final_answer": answer,
                "iteration": iteration,
                "selected_skill": state.get("selected_skill"),
                "trace": _trace(
                    "orchestrator",
                    "Marked complete after successful execution",
                    {"final_answer_preview": str(answer)[:200]},
                ),
            }

        payload = {
            "goal": goal,
            "context": state.get("context") or {},
            "selected_skill": state.get("selected_skill"),
            "proposal": state.get("proposal"),
            "verification": state.get("verification"),
            "execution_result": execution,
            "feedback": state.get("feedback"),
            "iteration": iteration,
        }
        result = chat_json(
            system=(
                "You are the Orchestrator of a standardized AI agent. "
                "Choose the next decision and skill. Respond ONLY with JSON: "
                '{"decision":"propose"|"complete"|"fail","selected_skill":"...",'
                '"rationale":"..."}'
            ),
            user=skill_catalog_text(skills) + "\n\nState:\n" + json.dumps(payload, default=str),
            model=model,
        )

        decision = str(result.get("decision") or "propose").lower()
        selected = result.get("selected_skill") or state.get("selected_skill")
        if selected not in skills and skills:
            selected = next(iter(skills))

        if decision == "complete":
            return {
                "phase": "done",
                "final_answer": state.get("final_answer")
                or (execution or {}).get("output")
                or "Completed.",
                "iteration": iteration,
                "selected_skill": selected,
                "trace": _trace("orchestrator", result.get("rationale") or "Complete", result),
            }
        if decision == "fail":
            return {
                "phase": "failed",
                "error": result.get("rationale") or "Orchestrator failed the run",
                "iteration": iteration,
                "selected_skill": selected,
                "trace": _trace("orchestrator", "Failed", result),
            }

        return {
            "phase": "propose",
            "selected_skill": selected,
            "iteration": iteration,
            "proposal": None,
            "verification": None,
            "propose_attempts": 0,
            "trace": _trace(
                "orchestrator",
                f"Route to propose via skill '{selected}'",
                result,
            ),
        }

    return orchestrator


def make_proposer(skills: dict[str, Skill], model: str) -> NodeFn:
    def propose(state: AgentState) -> dict[str, Any]:
        skill_name = state.get("selected_skill")
        if not skill_name or skill_name not in skills:
            return {
                "phase": "failed",
                "error": f"Unknown skill: {skill_name}",
                "trace": _trace("propose", "Missing skill", {"skill": skill_name}),
            }

        skill = skills[skill_name]
        attempts = int(state.get("propose_attempts") or 0)
        payload = {
            "goal": state.get("goal"),
            "context": state.get("context") or {},
            "feedback": state.get("feedback"),
            "propose_attempt": attempts,
            "max_retries": skill.manifest.max_propose_retries,
        }
        result = chat_json(
            system=(
                f"You are the Proposer. Skill: {skill.name}. "
                "Draft a concrete action proposal that obeys the skill. "
                "Respond ONLY with JSON: "
                '{"action":"...","plan":["..."],"deliverable_outline":"...",'
                '"tools_needed":["..."],"risks":["..."]}\n\n'
                + skill.prompt_block()
            ),
            user=json.dumps(payload, default=str),
            model=model,
        )
        return {
            "phase": "verify",
            "proposal": result,
            "propose_attempts": attempts + 1,
            "trace": _trace("propose", result.get("action") or "Drafted proposal", result),
        }

    return propose


def make_verifier(skills: dict[str, Skill], model: str) -> NodeFn:
    def verify(state: AgentState) -> dict[str, Any]:
        skill_name = state.get("selected_skill")
        skill = skills.get(skill_name or "")
        if skill is None:
            return {
                "phase": "failed",
                "error": f"Unknown skill for verification: {skill_name}",
                "trace": _trace("verify", "Missing skill", {}),
            }

        attempts = int(state.get("propose_attempts") or 0)
        payload = {
            "goal": state.get("goal"),
            "proposal": state.get("proposal"),
            "constraints": skill.manifest.constraints,
            "success_criteria": skill.manifest.success_criteria,
            "propose_attempt": attempts - 1,
            "max_retries": skill.manifest.max_propose_retries,
        }
        # Help mock mode see attempt index
        user = (
            f"Propose attempt: {attempts - 1}\nMax retries: {skill.manifest.max_propose_retries}\n"
            + json.dumps(payload, default=str)
        )
        result = chat_json(
            system=(
                "You are the Verifier. Approve only proposals that satisfy skill "
                "constraints and success criteria. Respond ONLY with JSON: "
                '{"approved":true|false,"score":0-1,"issues":["..."],'
                '"suggestions":["..."]}\n\n'
                + skill.prompt_block()
            ),
            user=user,
            model=model,
        )
        approved = bool(result.get("approved"))
        if approved:
            return {
                "phase": "execute",
                "verification": result,
                "feedback": None,
                "trace": _trace("verify", "Approved proposal", result),
            }

        if attempts > skill.manifest.max_propose_retries:
            return {
                "phase": "failed",
                "verification": result,
                "error": "Proposal rejected after max retries",
                "feedback": "; ".join(result.get("issues") or []) or "Rejected",
                "trace": _trace("verify", "Rejected — retries exhausted", result),
            }

        suggestions = result.get("suggestions") or []
        issues = result.get("issues") or []
        feedback = "; ".join([*issues, *suggestions]) or "Revise the proposal"
        return {
            "phase": "propose",
            "verification": result,
            "feedback": feedback,
            "trace": _trace("verify", "Rejected — send back to propose", result),
        }

    return verify


def make_executor(skills: dict[str, Skill], model: str) -> NodeFn:
    def execute(state: AgentState) -> dict[str, Any]:
        skill_name = state.get("selected_skill")
        skill = skills.get(skill_name or "")
        if skill is None:
            return {
                "phase": "failed",
                "error": f"Unknown skill for execution: {skill_name}",
                "trace": _trace("execute", "Missing skill", {}),
            }

        payload = {
            "goal": state.get("goal"),
            "context": state.get("context") or {},
            "proposal": state.get("proposal"),
            "verification": state.get("verification"),
        }
        result = chat_json(
            system=(
                "You are the Executor. Carry out the approved proposal using the skill. "
                "Respond ONLY with JSON: "
                '{"status":"success"|"error","output":"...","artifacts":[]}\n\n'
                + skill.prompt_block()
            ),
            user="Goal: "
            + str(state.get("goal") or "")
            + "\n"
            + json.dumps(payload, default=str),
            model=model,
        )
        status = str(result.get("status") or "success").lower()
        if status != "success":
            return {
                "phase": "failed",
                "execution_result": result,
                "error": result.get("output") or "Execution failed",
                "trace": _trace("execute", "Execution failed", result),
            }
        return {
            "phase": "orchestrate",
            "execution_result": result,
            "trace": _trace("execute", "Execution succeeded", result),
        }

    return execute
