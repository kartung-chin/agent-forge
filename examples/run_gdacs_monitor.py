"""Build a GDACS disaster-monitoring agent from the skills/ directory."""

from pathlib import Path

from agent_factory import AgentFactory

SKILLS = Path(__file__).resolve().parents[1] / "skills"


def main() -> None:
    factory = AgentFactory.from_skills_dir(SKILLS)
    agent = factory.build(
        "gdacs-monitor",
        skills=["gdacs-disaster-monitor"],
        description="Monitor natural disasters from GDACS and brief priority alerts",
    )
    print("Agent:", agent.describe()["name"])
    print("Skills:", ", ".join(agent.skills))
    print("Mode:", agent.describe()["llm_mode"])
    print("---")

    result = agent.invoke(
        "Monitor red and orange GDACS alerts worldwide for the last 7 days. "
        "Prioritize earthquakes, cyclones, and floods; give a short situational briefing."
    )
    for event in result.get("trace") or []:
        print(f"[{event['step']}] {event['node']}: {event['summary']}")
    print("---")
    print(result.get("final_answer") or result.get("error"))


if __name__ == "__main__":
    main()
