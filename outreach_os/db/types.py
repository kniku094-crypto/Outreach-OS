"""AI-related types and enums."""

from enum import Enum
from typing import NamedTuple


class TaskType(Enum):
    """Defines different types of AI tasks."""

    RESEARCH_SUMMARY = "research_summary"
    PAIN_DETECTION = "pain_detection"
    STRATEGY = "strategy"
    DRAFT = "draft"
    REVIEW = "review"
    QA = "qa"
    EXPLAIN = "explain"
    SUMMARIZE = "summarize"
    CLASSIFY = "classify"
    SCORE = "score"


class AIProviderConfig(NamedTuple):
    """Configuration for an AI provider in the gateway."""
    name: str
    priority: int
    enabled: bool