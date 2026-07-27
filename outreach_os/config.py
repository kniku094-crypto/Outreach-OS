"""Configuration loading and persistence."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
import os
from pathlib import Path
from typing import Any

from outreach_os.exceptions import ConfigurationError


@dataclass(slots=True)
class ReminderConfig:
    """Controls follow-up scheduling defaults."""

    default_followup_days: int = 2
    timezone: str = "Asia/Kolkata"
    working_hours_start: str = "09:30"
    working_hours_end: str = "18:30"
    business_days_only: bool = True
    holidays: list[str] = field(default_factory=list)


@dataclass(slots=True)
class AIConfig:
    """AI provider configuration."""

    provider: str = "manual"
    model: str = "manual-review"
    prompt_root: str = "templates/prompts"
    prompt_version: str = "v1"
    request_timeout_seconds: int = 20
    temperature: float = 0.2
    max_output_tokens: int = 700
    openai_api_key_env: str = "OPENAI_API_KEY"
    anthropic_api_key_env: str = "ANTHROPIC_API_KEY"
    gemini_api_key_env: str = "GEMINI_API_KEY"
    groq_api_key_env: str = "GROQ_API_KEY"
    openai_base_url: str = "https://api.openai.com/v1"
    anthropic_base_url: str = "https://api.anthropic.com/v1"
    gemini_base_url: str = "https://generativelanguage.googleapis.com/v1beta"
    groq_base_url: str = "https://api.groq.com/openai/v1"
    ollama_base_url: str = "http://localhost:11434"


@dataclass(slots=True)
class PathConfig:
    """Filesystem paths used by the application."""

    database: str = "data/outreach.sqlite"
    imports_dir: str = "data/imports"
    exports_dir: str = "data/exports"
    backup_dir: str = "data/backups"
    logs_dir: str = "logs"
    reports_dir: str = "reports"
    templates_dir: str = "templates"
    assets_dir: str = "assets"


@dataclass(slots=True)
class BrowserConfig:
    """Browser/clipboard integrations that remain human-controlled."""

    command: str = ""
    clipboard_command: str = ""
    allow_url_open: bool = True
    allow_clipboard_copy: bool = True


@dataclass(slots=True)
class IntelligenceConfig:
    """Lead scoring and prioritization rules."""

    today_threshold: int = 90
    tomorrow_threshold: int = 80
    later_threshold: int = 60
    preferred_industries: list[str] = field(
        default_factory=lambda: ["Food & Beverage", "Health & Wellness", "Beauty"]
    )
    contactability_weight: int = 20
    research_depth_weight: int = 18
    opportunity_weight: int = 25
    execution_weight: int = 17
    fit_weight: int = 10
    confidence_weight: int = 10


@dataclass(slots=True)
class AppConfig:
    """Top-level application configuration."""

    app_name: str = "Outreach OS"
    environment: str = "local"
    default_campaign: str = "Primary Outreach"
    paths: PathConfig = field(default_factory=PathConfig)
    reminders: ReminderConfig = field(default_factory=ReminderConfig)
    ai: AIConfig = field(default_factory=AIConfig)
    browser: BrowserConfig = field(default_factory=BrowserConfig)
    intelligence: IntelligenceConfig = field(default_factory=IntelligenceConfig)

    def to_dict(self) -> dict[str, Any]:
        """Return the config as a serializable dictionary."""

        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AppConfig":
        """Create a typed config object from a dictionary."""

        return cls(
            app_name=data.get("app_name", "Outreach OS"),
            environment=data.get("environment", "local"),
            default_campaign=data.get("default_campaign", "Primary Outreach"),
            paths=PathConfig(**data.get("paths", {})),
            reminders=ReminderConfig(**data.get("reminders", {})),
            ai=AIConfig(**data.get("ai", {})),
            browser=BrowserConfig(**data.get("browser", {})),
            intelligence=IntelligenceConfig(**data.get("intelligence", {})),
        )


def discover_project_root(start: Path | None = None) -> Path:
    """Find the project root by walking upwards until templates/data are found."""

    current = (start or Path.cwd()).resolve()
    env_root = os.environ.get("OUTREACH_OS_ROOT")
    if env_root:
        return Path(env_root).expanduser().resolve()

    for candidate in (current, *current.parents):
        if (candidate / "outreach_os").exists():
            return candidate
    return current


def config_path(project_root: Path) -> Path:
    """Return the config file path for the project."""

    return project_root / "data" / "config.json"


def load_config(project_root: Path | None = None) -> AppConfig:
    """Load the config file or raise a helpful error."""

    root = discover_project_root(project_root)
    path = config_path(root)
    if not path.exists():
        raise ConfigurationError(
            f"Config file not found at {path}. Run `python -m outreach_os init` first."
        )
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ConfigurationError(f"Config file is invalid JSON: {path}") from exc
    return AppConfig.from_dict(payload)


def save_config(config: AppConfig, project_root: Path | None = None) -> Path:
    """Persist the config file to disk."""

    root = discover_project_root(project_root)
    path = config_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(config.to_dict(), indent=2), encoding="utf-8")
    return path


def update_config_value(config: AppConfig, dotted_key: str, raw_value: str) -> AppConfig:
    """Update a dotted config key with a string value."""

    data = config.to_dict()
    parts = dotted_key.split(".")
    target: dict[str, Any] = data
    for part in parts[:-1]:
        next_value = target.get(part)
        if not isinstance(next_value, dict):
            raise ConfigurationError(f"Unknown config path: {dotted_key}")
        target = next_value

    leaf = parts[-1]
    if leaf not in target:
        raise ConfigurationError(f"Unknown config key: {dotted_key}")

    current = target[leaf]
    if isinstance(current, bool):
        target[leaf] = raw_value.strip().lower() in {"1", "true", "yes", "on"}
    elif isinstance(current, int):
        target[leaf] = int(raw_value)
    elif isinstance(current, list):
        target[leaf] = [item.strip() for item in raw_value.split(",") if item.strip()]
    else:
        target[leaf] = raw_value

    return AppConfig.from_dict(data)
