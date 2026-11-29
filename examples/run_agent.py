"""Minimal example: build a standardized agent from the skills/ directory."""

from pathlib import Path

from agent_factory import AgentFactory

SKILLS = Path(__file__).resolve().parents[1] / "skills"


def main() -> None:
    factory = AgentFactory.from_skills_dir(SKILLS)
    agent = factory.build(
        "research-agent",
        skills=["web-research", "task-planner"],
        description="Research + planning agent stamped by the factory",
    )
    print("Agent:", agent.describe()["name"])
    print("Skills:", ", ".join(agent.skills))
    print("Mode:", agent.describe()["llm_mode"])
    print("---")

    result = agent.invoke(
        "Plan and research how to introduce a propose/verify loop into an existing chatbot."
    )
    for event in result.get("trace") or []:
        print(f"[{event['step']}] {event['node']}: {event['summary']}")
    print("---")
    print(result.get("final_answer") or result.get("error"))


if __name__ == "__main__":
    main()
