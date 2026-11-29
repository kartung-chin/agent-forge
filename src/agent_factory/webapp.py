"""FastAPI console for browsing skills and running factory-built agents."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from agent_factory.factory import AgentFactory
from agent_factory.graph import graph_blueprint
from agent_factory.llm import has_openai_key


class RunRequest(BaseModel):
    goal: str = Field(..., min_length=1)
    name: str = "factory-agent"
    skills: list[str] | None = None
    max_iterations: int = Field(default=6, ge=1, le=20)
    model: str = "gpt-4o-mini"
    context: dict[str, Any] = Field(default_factory=dict)


def _default_skills_dir() -> Path:
    return Path(__file__).resolve().parents[2] / "skills"


def create_app(skills_dir: str | Path | None = None) -> FastAPI:
    root = Path(skills_dir) if skills_dir else _default_skills_dir()
    static_dir = Path(__file__).resolve().parent / "static"

    app = FastAPI(
        title="AI Agent Factory",
        description="Generate standardized LangGraph agents from skill YAML + Markdown.",
        version="0.1.0",
    )

    def factory() -> AgentFactory:
        if not root.is_dir():
            raise HTTPException(status_code=500, detail=f"Skills directory missing: {root}")
        return AgentFactory.from_skills_dir(root)

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {
            "ok": True,
            "llm_mode": "openai" if has_openai_key() else "mock",
            "skills_dir": str(root),
        }

    @app.get("/api/skills")
    def list_skills() -> dict[str, Any]:
        f = factory()
        return {"skills": f.list_skills(), "count": len(f.skills)}

    @app.get("/api/skills/{name}")
    def get_skill(name: str) -> dict[str, Any]:
        f = factory()
        try:
            skill = f.get_skill(name)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        data = skill.to_public_dict()
        data["instructions"] = skill.instructions
        return data

    @app.get("/api/graph")
    def get_graph() -> dict[str, Any]:
        return graph_blueprint()

    @app.post("/api/run")
    def run_agent(body: RunRequest) -> dict[str, Any]:
        f = factory()
        try:
            agent = f.build(
                body.name,
                skills=body.skills,
                model=body.model,
                max_iterations=body.max_iterations,
            )
        except (KeyError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        result = agent.invoke(
            body.goal,
            context=body.context,
            max_iterations=body.max_iterations,
        )
        return {
            "agent": agent.describe(),
            "result": {
                "phase": result.get("phase"),
                "final_answer": result.get("final_answer"),
                "error": result.get("error"),
                "selected_skill": result.get("selected_skill"),
                "proposal": result.get("proposal"),
                "verification": result.get("verification"),
                "execution_result": result.get("execution_result"),
                "trace": result.get("trace"),
                "iteration": result.get("iteration"),
            },
        }

    if static_dir.is_dir():
        app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    @app.get("/", response_class=HTMLResponse)
    def index() -> FileResponse:
        index_path = static_dir / "index.html"
        if not index_path.is_file():
            raise HTTPException(status_code=404, detail="UI not found")
        return FileResponse(index_path)

    return app


app = create_app()
