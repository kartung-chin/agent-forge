"""AI Agent Factory — generate standardized LangGraph agents from skill definitions."""

from agent_factory.factory import AgentFactory, BuiltAgent
from agent_factory.schema import Skill, SkillManifest
from agent_factory.loader import load_skill, load_skills_dir

__all__ = [
    "AgentFactory",
    "BuiltAgent",
    "Skill",
    "SkillManifest",
    "load_skill",
    "load_skills_dir",
]

__version__ = "0.1.0"


def main() -> None:
    from agent_factory.cli import main as cli_main

    cli_main()
