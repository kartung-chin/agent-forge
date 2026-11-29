"""AgentFactory — turn skill directories into standardized LangGraph agents."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from agent_factory.graph import build_agent_graph, graph_blueprint
from agent_factory.loader import load_skills_dir
from agent_factory.llm import has_openai_key
from agent_factory.schema import AgentSpec, Skill
from agent_factory.state import AgentState


@dataclass
class BuiltAgent:
    """A compiled, runnable agent with metadata."""

    name: str
    description: str
    skills: dict[str, Skill]
    graph: Any
    spec: AgentSpec
    model: str

    def invoke(
        self,
        goal: str,
        *,
        context: dict[str, Any] | None = None,
        max_iterations: int | None = None,
    ) -> AgentState:
        initial: AgentState = {
            "goal": goal,
            "context": context or {},
            "selected_skill": None,
            "proposal": None,
            "verification": None,
            "execution_result": None,
            "feedback": None,
            "phase": "orchestrate",
            "iteration": 0,
            "propose_attempts": 0,
            "max_iterations": max_iterations or self.spec.max_iterations,
            "final_answer": None,
            "error": None,
            "trace": [],
        }
        result = self.graph.invoke(initial)
        # Renumber trace steps for readability
        for i, event in enumerate(result.get("trace") or [], start=1):
            event["step"] = i
        return result

    def describe(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "model": self.model,
            "max_iterations": self.spec.max_iterations,
            "skills": [s.to_public_dict() for s in self.skills.values()],
            "graph": graph_blueprint(),
            "llm_mode": "openai" if has_openai_key() else "mock",
        }


@dataclass
class AgentFactory:
    """Load skills and mint consistent orchestrator/propose/verify/execute agents."""

    skills: dict[str, Skill] = field(default_factory=dict)
    default_model: str = "gpt-4o-mini"
    skills_root: str | None = None

    @classmethod
    def from_skills_dir(
        cls,
        path: str | Path,
        *,
        model: str = "gpt-4o-mini",
    ) -> AgentFactory:
        skills = load_skills_dir(path)
        return cls(skills=skills, default_model=model, skills_root=str(Path(path).resolve()))

    def list_skills(self) -> list[dict[str, Any]]:
        return [s.to_public_dict() for s in self.skills.values()]

    def get_skill(self, name: str) -> Skill:
        if name not in self.skills:
            raise KeyError(f"Unknown skill '{name}'. Available: {', '.join(sorted(self.skills))}")
        return self.skills[name]

    def build(
        self,
        name: str,
        *,
        skills: list[str] | None = None,
        description: str = "",
        model: str | None = None,
        max_iterations: int = 6,
    ) -> BuiltAgent:
        selected_names = skills or list(self.skills.keys())
        if not selected_names:
            raise ValueError("No skills available to build an agent")

        selected: dict[str, Skill] = {}
        for skill_name in selected_names:
            selected[skill_name] = self.get_skill(skill_name)

        resolved_model = model or self.default_model
        spec = AgentSpec(
            name=name,
            description=description
            or f"Standardized agent with skills: {', '.join(selected)}",
            skills=list(selected.keys()),
            max_iterations=max_iterations,
            model=resolved_model,
        )
        graph = build_agent_graph(selected, model=resolved_model)
        return BuiltAgent(
            name=name,
            description=spec.description,
            skills=selected,
            graph=graph,
            spec=spec,
            model=resolved_model,
        )
