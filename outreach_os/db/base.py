"""Base classes and interfaces for AI providers."""

from abc import ABC, abstractmethod
from typing import Any, Type

# Placeholder for typed context objects. In a real implementation,
# these would be defined in a types file (e.g., services/ai/contexts.py).
Task = Any
TaskResult = Any
CostEstimate = Any # e.g., a dataclass with currency and amount
LatencyEstimate = Any # e.g., a dataclass with avg and p95 in ms


class AIProvider(ABC):
    """Abstract base class for all AI providers."""

    @property
    @abstractmethod
    def name(self) -> str:
        """The unique name of the AI provider (e.g., 'gemini', 'openai', 'ollama')."""
        pass

    @abstractmethod
    def supports(self, task_type: Type[Task]) -> bool:
        """
        Returns True if the provider can execute the given task type.
        """
        pass

    @abstractmethod
    def estimate_cost(self, task: Task) -> CostEstimate:
        """Estimates the cost of running a specific task."""
        pass

    @abstractmethod
    def estimate_latency(self, task: Task) -> LatencyEstimate:
        """Estimates the latency for a specific task."""
        pass

    @abstractmethod
    def run(self, task: Task) -> TaskResult:
        """Executes a specific, typed task and returns a typed result."""
        pass