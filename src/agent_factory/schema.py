"""Skill and agent configuration schemas."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


class SkillInput(BaseModel):
    name: str
    type: Literal["string", "number", "boolean", "object", "array"] = "string"
    description: str = ""
    required: bool = True


class SkillManifest(BaseModel):
    """YAML-side skill contract — identity, constraints, and success criteria."""

    name: str = Field(..., min_length=1, pattern=r"^[a-z0-9][a-z0-9_-]*$")
    description: str = Field(..., min_length=1)
    version: str = "1.0.0"
    role: Literal["specialist", "tool", "policy"] = "specialist"
    inputs: list[SkillInput] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    success_criteria: list[str] = Field(default_factory=list)
    tools: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    max_propose_retries: int = Field(default=2, ge=0, le=10)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        return value.strip().lower()


class Skill(BaseModel):
    """Fully loaded skill: YAML manifest + Markdown instructions."""

    manifest: SkillManifest
    instructions: str
    source_dir: str | None = None

    @property
    def name(self) -> str:
        return self.manifest.name

    @property
    def description(self) -> str:
        return self.manifest.description

    def prompt_block(self) -> str:
        """Render a compact skill brief for LLM nodes."""
        lines = [
            f"# Skill: {self.manifest.name}",
            f"Description: {self.manifest.description}",
            f"Role: {self.manifest.role}",
        ]
        if self.manifest.constraints:
            lines.append("Constraints:")
            lines.extend(f"- {c}" for c in self.manifest.constraints)
        if self.manifest.success_criteria:
            lines.append("Success criteria:")
            lines.extend(f"- {c}" for c in self.manifest.success_criteria)
        if self.manifest.tools:
            lines.append("Allowed tools: " + ", ".join(self.manifest.tools))
        lines.append("")
        lines.append("## Instructions")
        lines.append(self.instructions.strip())
        return "\n".join(lines)

    def to_public_dict(self) -> dict[str, Any]:
        return {
            "name": self.manifest.name,
            "description": self.manifest.description,
            "version": self.manifest.version,
            "role": self.manifest.role,
            "inputs": [i.model_dump() for i in self.manifest.inputs],
            "constraints": list(self.manifest.constraints),
            "success_criteria": list(self.manifest.success_criteria),
            "tools": list(self.manifest.tools),
            "tags": list(self.manifest.tags),
            "max_propose_retries": self.manifest.max_propose_retries,
            "instructions_preview": self.instructions.strip()[:400],
            "source_dir": self.source_dir,
        }


class AgentSpec(BaseModel):
    """Declarative agent recipe produced by the factory."""

    name: str
    description: str = ""
    skills: list[str] = Field(default_factory=list)
    max_iterations: int = Field(default=6, ge=1, le=50)
    model: str = "gpt-4o-mini"
