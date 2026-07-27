"""Base protocol for AI providers."""

from __future__ import annotations

from abc import ABC, abstractmethod

from outreach_os.models.types import GenerationRequest, GenerationResponse


class AIProvider(ABC):
    """Provider interface used by the application layer."""

    provider_name: str
    model_name: str

    @abstractmethod
    def generate(self, request: GenerationRequest) -> GenerationResponse:
        """Generate text from the requested prompt."""
