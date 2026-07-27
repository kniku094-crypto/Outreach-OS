"""AI Gateway for intelligent provider selection and fallback."""

import logging
from typing import Any, Dict, List, Optional

from outreach_os.exceptions import AIProviderError
from outreach_os.services.ai.base import AIProvider, Task, TaskResult
from outreach_os.services.ai.heuristic_provider import HeuristicProvider
from outreach_os.services.ai.types import AIProviderConfig, TaskType

logger = logging.getLogger(__name__)



class AIGateway:
    """
    Manages multiple AI providers, selecting the best one based on priority,
    availability, and task type, with a robust fallback mechanism.
    """

    def __init__(self, providers: List[AIProvider], provider_configs: List[AIProviderConfig]):
        self._providers: Dict[str, AIProvider] = {p.name: p for p in providers}
        # Sort configs by priority (lower number = higher priority)
        self._provider_configs = sorted(provider_configs, key=lambda x: x.priority)

        # Ensure HeuristicProvider is always available as a fallback
        if "heuristic" not in self._providers:
            self._providers["heuristic"] = HeuristicProvider()
            self._provider_configs.append(AIProviderConfig(name="heuristic", priority=999, enabled=True))
            self._provider_configs = sorted(self._provider_configs, key=lambda x: x.priority)

    def _get_available_providers(self) -> List[AIProvider]:
        """Returns a list of enabled providers in priority order."""
        available_providers = []
        for config in self._provider_configs:
            if config.enabled and config.name in self._providers:
                available_providers.append(self._providers[config.name])
        return available_providers

    def run(self, task: Task) -> Optional[TaskResult]:
        """
        Executes a task using the best available provider based on priority,
        capability, and availability, with a robust fallback mechanism.
        """
        task_name = type(task).__name__
        for provider in self._get_available_providers():
            # Future enhancement: Use supports(), estimate_cost(), and estimate_latency()
            # to make an intelligent choice before attempting to run.
            if not provider.supports(type(task)):
                logger.debug(f"Provider '{provider.name}' does not support task '{task_name}'. Skipping.")
                continue

            try:
                logger.info(f"Attempting task '{task_name}' with provider '{provider.name}'")
                result = provider.run(task)
                if result:
                    logger.info(f"Task '{task_name}' completed successfully with provider '{provider.name}'")
                    return result
            except AIProviderError as e:
                logger.warning(f"Provider '{provider.name}' failed for task '{task_name}': {e}. Falling back...")
            except Exception as e:
                logger.error(f"Unexpected error with provider '{provider.name}' for task '{task_name}': {e}. Falling back...")
        logger.error(f"All providers failed for task '{task_name}'.")
        return None