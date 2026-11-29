from pathlib import Path

from agent_factory.factory import AgentFactory
from agent_factory.graph import graph_blueprint


ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"


def test_graph_blueprint_has_four_nodes():
    bp = graph_blueprint()
    ids = [n["id"] for n in bp["nodes"]]
    assert ids == ["orchestrator", "propose", "verify", "execute"]


def test_build_and_run_mock_agent():
    factory = AgentFactory.from_skills_dir(SKILLS)
    agent = factory.build(
        "unit-agent",
        skills=["web-research", "task-planner"],
        max_iterations=8,
    )
    result = agent.invoke(
        "Research the benefits of standardized agent architectures and summarize takeaways."
    )
    assert result["phase"] == "done"
    assert result.get("final_answer")
    nodes = [e["node"] for e in result.get("trace") or []]
    assert "orchestrator" in nodes
    assert "propose" in nodes
    assert "verify" in nodes
    assert "execute" in nodes


def test_describe_includes_llm_mode():
    factory = AgentFactory.from_skills_dir(SKILLS)
    agent = factory.build("desc-agent", skills=["code-review"])
    desc = agent.describe()
    assert desc["llm_mode"] in {"mock", "openai"}
    assert desc["graph"]["entry"] == "orchestrator"
