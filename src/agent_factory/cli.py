"""CLI for listing skills, inspecting the graph, and running agents."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from agent_factory.factory import AgentFactory
from agent_factory.graph import graph_blueprint
from agent_factory.llm import has_openai_key


def _default_skills_dir() -> Path:
    here = Path(__file__).resolve()
    repo = here.parents[2]
    candidate = repo / "skills"
    if candidate.is_dir():
        return candidate
    return Path.cwd() / "skills"


def cmd_list(args: argparse.Namespace) -> int:
    factory = AgentFactory.from_skills_dir(args.skills_dir)
    skills = factory.list_skills()
    if not skills:
        print(f"No skills found in {args.skills_dir}")
        return 1
    for skill in skills:
        tags = f" [{', '.join(skill['tags'])}]" if skill.get("tags") else ""
        print(f"- {skill['name']}{tags}: {skill['description']}")
    return 0


def cmd_graph(_: argparse.Namespace) -> int:
    print(json.dumps(graph_blueprint(), indent=2))
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    factory = AgentFactory.from_skills_dir(args.skills_dir, model=args.model)
    skill_names = args.skill or None
    agent = factory.build(
        args.name,
        skills=skill_names,
        max_iterations=args.max_iterations,
        model=args.model,
    )
    print(
        f"Running agent '{agent.name}' "
        f"(skills={', '.join(agent.skills)}; mode={'openai' if has_openai_key() else 'mock'})"
    )
    result = agent.invoke(args.goal, max_iterations=args.max_iterations)
    for event in result.get("trace") or []:
        print(f"[{event.get('step')}] {event.get('node')}: {event.get('summary')}")
    if result.get("phase") == "done":
        print("\nFinal answer:")
        print(result.get("final_answer") or "")
        return 0
    print("\nFailed:", result.get("error") or "unknown error", file=sys.stderr)
    return 1


def cmd_serve(args: argparse.Namespace) -> int:
    import uvicorn

    from agent_factory.webapp import create_app

    app = create_app(skills_dir=args.skills_dir)
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agent-factory",
        description="Generate and run standardized LangGraph agents from skill YAML + Markdown.",
    )
    parser.add_argument(
        "--skills-dir",
        default=str(_default_skills_dir()),
        help="Directory containing skill folders (skill.yaml + SKILL.md)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_list = sub.add_parser("list", help="List loaded skills")
    p_list.set_defaults(func=cmd_list)

    p_graph = sub.add_parser("graph", help="Print the standard graph blueprint")
    p_graph.set_defaults(func=cmd_graph)

    p_run = sub.add_parser("run", help="Build and invoke an agent")
    p_run.add_argument("goal", help="Goal for the agent to accomplish")
    p_run.add_argument("--name", default="factory-agent", help="Agent name")
    p_run.add_argument(
        "--skill",
        action="append",
        help="Skill to include (repeatable). Default: all skills.",
    )
    p_run.add_argument("--model", default="gpt-4o-mini")
    p_run.add_argument("--max-iterations", type=int, default=6)
    p_run.set_defaults(func=cmd_run)

    p_serve = sub.add_parser("serve", help="Start the Agent Factory web console")
    p_serve.add_argument("--host", default="0.0.0.0")
    p_serve.add_argument("--port", type=int, default=8765)
    p_serve.set_defaults(func=cmd_serve)

    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    raise SystemExit(args.func(args))
