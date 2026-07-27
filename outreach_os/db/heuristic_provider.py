"""Heuristic AI provider for deterministic rule-based operations."""

from typing import Any, Dict, List, Optional, Type

from outreach_os.services.ai.base import (
    AIProvider,
    CostEstimate,
    LatencyEstimate,
    Task,
    TaskResult,
)


class HeuristicProvider(AIProvider):
    """
    A provider that uses deterministic rules instead of external AI models.
    Ensures system functionality even when AI is unavailable.
    """

    @property
    def name(self) -> str:
        return "heuristic"

    def supports(self, task_type: Type[Task]) -> bool:
        """
        The HeuristicProvider is a generalist and supports many core tasks.
        """
        # In a real implementation, we would check against a list of supported task types.
        # from outreach_os.services.ai.tasks import DraftTask, ExplainTask
        # return task_type in [DraftTask, ExplainTask]
        return True

    def estimate_cost(self, task: Task) -> CostEstimate:
        """Heuristic operations are always free."""
        return {"currency": "USD", "amount": 0.0}

    def estimate_latency(self, task: Task) -> LatencyEstimate:
        """Heuristic operations are nearly instantaneous."""
        return {"average_ms": 2, "p95_ms": 5}

    def run(self, task: Task) -> Optional[TaskResult]:
        """
        Executes a task using deterministic rules based on the task type.
        """
        # This is where you would check the type of the task object.
        # from outreach_os.services.ai.tasks import DraftTask, DraftResult
        # if isinstance(task, DraftTask):
        #     # ... logic to create a draft ...
        #     return DraftResult(...)
        #
        # For now, we return a placeholder.
        print(f"HeuristicProvider running task: {type(task).__name__}")
        return None