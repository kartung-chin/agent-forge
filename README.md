# Agent Factory

A LangGraph framework that stamps out **standardized AI agents** from skill definitions.

Every agent shares the same four components:

1. **Orchestrator** — selects a skill and decides the next move  
2. **Propose** — drafts an action plan from the skill’s Markdown instructions  
3. **Verifier** — checks constraints & success criteria from `skill.yaml`  
4. **Execute** — carries out the approved proposal  

You author behavior as folders of `skill.yaml` + `SKILL.md`. The factory wires the graph.

## Quick start

```bash
# Install (uv recommended)
uv sync

# List skills
uv run agent-factory list

# Run an agent (works without an API key via mock LLM)
uv run agent-factory run "Research benefits of standardized agent architectures"

# Open the factory console
uv run agent-factory serve --port 8765
```

Optional: set `OPENAI_API_KEY` for live model calls. Without it, a deterministic mock LLM drives the same loop so demos stay runnable.

## Skill format

Each skill is a directory:

```text
skills/web-research/
  skill.yaml   # contract: name, constraints, success criteria, tools
  SKILL.md     # natural-language instructions for propose/verify/execute

skills/gdacs-disaster-monitor/
  skill.yaml   # GDACS monitoring contract (filters, constraints, tools)
  SKILL.md     # how to query GDACS feeds/API and brief priority alerts
```

Example: stamp a GDACS monitor with `uv run python examples/run_gdacs_monitor.py`
or `uv run agent-factory run "Monitor red/orange GDACS alerts for the last 7 days"`.

### `skill.yaml`

```yaml
name: web-research
description: Research a topic and produce a concise briefing.
version: "1.0.0"
role: specialist
constraints:
  - Stay within the stated topic
success_criteria:
  - Delivers key findings and practical takeaways
tools:
  - search
max_propose_retries: 2
```

### `SKILL.md`

Markdown playbook the propose / verify / execute nodes receive as context.

## Python API

```python
from agent_factory import AgentFactory

factory = AgentFactory.from_skills_dir("skills")
agent = factory.build(
    "research-agent",
    skills=["web-research", "task-planner"],
)
result = agent.invoke("Summarize three benefits of propose/verify agent loops")
print(result["final_answer"])
print(result["trace"])
```

## Topology

```text
START → orchestrator ⇄ propose → verify → execute → orchestrator → END
                     ↑___________|
```

Rejected proposals loop back to **propose** until approved or `max_propose_retries` is exhausted.

## Project layout

```text
src/agent_factory/   # factory, LangGraph nodes, CLI, web console
skills/              # example skills
examples/            # scripts
tests/               # unit tests
```

## Develop

```bash
uv run pytest
uv run ruff check src tests
```
