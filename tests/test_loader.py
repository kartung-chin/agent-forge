from pathlib import Path

import pytest

from agent_factory.loader import load_skill, load_skills_dir


ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"


def test_load_web_research_skill():
    skill = load_skill(SKILLS / "web-research")
    assert skill.name == "web-research"
    assert "Research" in skill.instructions
    assert skill.manifest.constraints
    assert skill.manifest.success_criteria


def test_load_gdacs_disaster_monitor_skill():
    skill = load_skill(SKILLS / "gdacs-disaster-monitor")
    assert skill.name == "gdacs-disaster-monitor"
    assert "GDACS" in skill.instructions
    assert "http_get" in skill.manifest.tools
    assert skill.manifest.constraints
    assert skill.manifest.success_criteria
    assert any(i.name == "query" for i in skill.manifest.inputs)


def test_load_skills_dir():
    skills = load_skills_dir(SKILLS)
    assert set(skills) >= {
        "web-research",
        "code-review",
        "task-planner",
        "gdacs-disaster-monitor",
    }


def test_missing_yaml_raises(tmp_path: Path):
    d = tmp_path / "broken"
    d.mkdir()
    (d / "SKILL.md").write_text("# hi", encoding="utf-8")
    with pytest.raises(FileNotFoundError):
        load_skill(d)
