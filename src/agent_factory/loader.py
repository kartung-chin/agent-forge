"""Load skills from directories containing skill.yaml + SKILL.md."""

from __future__ import annotations

from pathlib import Path

import yaml

from agent_factory.schema import Skill, SkillManifest

SKILL_YAML_NAMES = ("skill.yaml", "skill.yml")
SKILL_MD_NAMES = ("SKILL.md", "skill.md", "INSTRUCTIONS.md")


def _read_yaml(path: Path) -> dict:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Skill YAML must be a mapping: {path}")
    return data


def _find_file(directory: Path, names: tuple[str, ...]) -> Path | None:
    for name in names:
        candidate = directory / name
        if candidate.is_file():
            return candidate
    return None


def load_skill(path: str | Path) -> Skill:
    """Load a single skill directory (skill.yaml + SKILL.md)."""
    directory = Path(path).resolve()
    if not directory.is_dir():
        raise FileNotFoundError(f"Skill directory not found: {directory}")

    yaml_path = _find_file(directory, SKILL_YAML_NAMES)
    md_path = _find_file(directory, SKILL_MD_NAMES)
    if yaml_path is None:
        raise FileNotFoundError(
            f"Missing skill.yaml in {directory}. Expected one of: {', '.join(SKILL_YAML_NAMES)}"
        )
    if md_path is None:
        raise FileNotFoundError(
            f"Missing SKILL.md in {directory}. Expected one of: {', '.join(SKILL_MD_NAMES)}"
        )

    manifest = SkillManifest.model_validate(_read_yaml(yaml_path))
    # Prefer directory name when YAML omits consistency; keep YAML as source of truth
    # but ensure folder name matches for discoverability.
    folder_name = directory.name.lower()
    if folder_name != manifest.name:
        # Allow alias folders; keep manifest.name authoritative.
        pass

    instructions = md_path.read_text(encoding="utf-8")
    if not instructions.strip():
        raise ValueError(f"Skill instructions are empty: {md_path}")

    return Skill(
        manifest=manifest,
        instructions=instructions,
        source_dir=str(directory),
    )


def load_skills_dir(path: str | Path) -> dict[str, Skill]:
    """Load every immediate subdirectory that looks like a skill."""
    root = Path(path).resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"Skills directory not found: {root}")

    skills: dict[str, Skill] = {}
    for child in sorted(root.iterdir()):
        if not child.is_dir() or child.name.startswith("."):
            continue
        if _find_file(child, SKILL_YAML_NAMES) is None:
            continue
        skill = load_skill(child)
        if skill.name in skills:
            raise ValueError(f"Duplicate skill name '{skill.name}' in {root}")
        skills[skill.name] = skill
    return skills
