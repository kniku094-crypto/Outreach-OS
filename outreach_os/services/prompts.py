"""Prompt loading, versioning, and rendering."""

from __future__ import annotations

from pathlib import Path

from outreach_os.config import AppConfig, discover_project_root
from outreach_os.exceptions import ConfigurationError
from outreach_os.models.types import PromptTemplate


class SafeFormatDict(dict[str, object]):
    """Return placeholders unchanged when a key is missing."""

    def __missing__(self, key: str) -> str:
        return "{" + key + "}"


class PromptManager:
    """Load prompt files without hardcoding prompt text in code."""

    def __init__(self, project_root: Path, config: AppConfig) -> None:
        self.project_root = discover_project_root(project_root)
        self.prompt_root = self.project_root / config.ai.prompt_root
        self.default_version = config.ai.prompt_version

    def load(self, name: str, version: str | None = None) -> PromptTemplate:
        """Load a prompt template by logical name and version."""

        selected_version = version or self.default_version
        candidates = [
            self.prompt_root / name / f"{selected_version}.md",
            self.prompt_root / name / f"{selected_version}.txt",
            self.prompt_root / f"{name}_{selected_version}.md",
            self.prompt_root / f"{name}_{selected_version}.txt",
        ]
        for path in candidates:
            if path.exists():
                return PromptTemplate(
                    name=name,
                    version=selected_version,
                    path=str(path),
                    content=path.read_text(encoding="utf-8"),
                )
        raise ConfigurationError(
            f"Prompt template `{name}` version `{selected_version}` not found under {self.prompt_root}"
        )

    def render(self, name: str, context: dict[str, object], version: str | None = None) -> str:
        """Render a prompt file with string formatting."""

        template = self.load(name, version)
        return template.content.format_map(SafeFormatDict(context))
