"""Provider implementations and factory."""

from __future__ import annotations

from dataclasses import asdict
import json
import os
from pathlib import Path
from typing import Any
from urllib import error, request

from outreach_os.config import AppConfig
from outreach_os.exceptions import ConfigurationError, ValidationError
from outreach_os.models.types import GenerationRequest, GenerationResponse, WebsiteResearchResult
from outreach_os.services.ai.base import AIProvider


class HeuristicProvider(AIProvider):
    """A local deterministic provider used when no remote AI is configured."""

    provider_name = "manual"
    model_name = "heuristic-v1"

    def generate(self, request_data: GenerationRequest) -> GenerationResponse:
        metadata = request_data.metadata or {}
        research = metadata.get("research")
        if isinstance(research, WebsiteResearchResult):
            lines = [
                f"This appears to be {research.brand_summary}.",
                f"Primary market: {research.industry}.",
                f"Category: {research.category}.",
                f"Platform: {research.detected_platform}.",
                f"Subscription: {research.subscription_summary}.",
            ]
            if research.pain_points:
                lines.append(f"Likely pain point: {research.pain_points[0]}.")
            lines.append(
                "These are heuristic estimates based on public information and should be validated manually."
            )
            content = " ".join(lines)
        else:
            content = "Manual provider active. No remote AI call was made."
        return GenerationResponse(
            provider=self.provider_name,
            model=self.model_name,
            content=content,
            raw_response={"mode": "heuristic"},
        )


class JSONHTTPProvider(AIProvider):
    """Common HTTP helper for remote JSON providers."""

    provider_name = "http"

    def __init__(self, app_config: AppConfig) -> None:
        self.app_config = app_config
        self.timeout = app_config.ai.request_timeout_seconds
        self.model_name = app_config.ai.model

    def _post_json(
        self,
        url: str,
        payload: dict[str, Any],
        headers: dict[str, str],
    ) -> dict[str, Any]:
        body = json.dumps(payload).encode("utf-8")
        http_request = request.Request(url, data=body, headers=headers, method="POST")
        try:
            with request.urlopen(http_request, timeout=self.timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except error.URLError as exc:
            raise ConfigurationError(
                f"{self.provider_name} request failed. Check network access and provider configuration."
            ) from exc
        except json.JSONDecodeError as exc:
            raise ValidationError(f"{self.provider_name} returned invalid JSON.") from exc


class OpenAIProvider(JSONHTTPProvider):
    """OpenAI Responses API adapter."""

    provider_name = "openai"

    def generate(self, request_data: GenerationRequest) -> GenerationResponse:
        api_key = os.environ.get(self.app_config.ai.openai_api_key_env)
        if not api_key:
            raise ConfigurationError(
                f"Missing environment variable: {self.app_config.ai.openai_api_key_env}"
            )
        payload = {
            "model": self.model_name,
            "input": request_data.prompt,
            "temperature": request_data.temperature,
            "max_output_tokens": request_data.max_output_tokens,
        }
        if request_data.system_prompt:
            payload["instructions"] = request_data.system_prompt
        raw_response = self._post_json(
            f"{self.app_config.ai.openai_base_url.rstrip('/')}/responses",
            payload,
            {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
        )
        content = str(raw_response.get("output_text", "")).strip()
        return GenerationResponse(
            provider=self.provider_name,
            model=self.model_name,
            content=content,
            raw_response=raw_response,
        )


class GroqProvider(JSONHTTPProvider):
    """Groq chat completions adapter."""

    provider_name = "groq"

    def generate(self, request_data: GenerationRequest) -> GenerationResponse:
        api_key = os.environ.get(self.app_config.ai.groq_api_key_env)
        if not api_key:
            raise ConfigurationError(
                f"Missing environment variable: {self.app_config.ai.groq_api_key_env}"
            )
        messages: list[dict[str, str]] = []
        if request_data.system_prompt:
            messages.append({"role": "system", "content": request_data.system_prompt})
        messages.append({"role": "user", "content": request_data.prompt})
        raw_response = self._post_json(
            f"{self.app_config.ai.groq_base_url.rstrip('/')}/chat/completions",
            {
                "model": self.model_name,
                "messages": messages,
                "temperature": request_data.temperature,
                "max_tokens": request_data.max_output_tokens,
            },
            {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
        )
        content = (
            raw_response.get("choices", [{}])[0]
            .get("message", {})
            .get("content", "")
            .strip()
        )
        return GenerationResponse(
            provider=self.provider_name,
            model=self.model_name,
            content=content,
            raw_response=raw_response,
        )


class OllamaProvider(JSONHTTPProvider):
    """Ollama generate adapter."""

    provider_name = "ollama"

    def generate(self, request_data: GenerationRequest) -> GenerationResponse:
        payload = {
            "model": self.model_name,
            "prompt": request_data.prompt,
            "stream": False,
            "options": {
                "temperature": request_data.temperature,
                "num_predict": request_data.max_output_tokens,
            },
        }
        if request_data.system_prompt:
            payload["system"] = request_data.system_prompt
        raw_response = self._post_json(
            f"{self.app_config.ai.ollama_base_url.rstrip('/')}/api/generate",
            payload,
            {"Content-Type": "application/json"},
        )
        content = str(raw_response.get("response", "")).strip()
        return GenerationResponse(
            provider=self.provider_name,
            model=self.model_name,
            content=content,
            raw_response=raw_response,
        )


class GeminiProvider(JSONHTTPProvider):
    """Gemini generateContent adapter."""

    provider_name = "gemini"

    def generate(self, request_data: GenerationRequest) -> GenerationResponse:
        api_key = os.environ.get(self.app_config.ai.gemini_api_key_env)
        if not api_key:
            raise ConfigurationError(
                f"Missing environment variable: {self.app_config.ai.gemini_api_key_env}"
            )
        contents = []
        if request_data.system_prompt:
            contents.append({"role": "user", "parts": [{"text": request_data.system_prompt}]})
        contents.append({"role": "user", "parts": [{"text": request_data.prompt}]})
        raw_response = self._post_json(
            f"{self.app_config.ai.gemini_base_url.rstrip('/')}/models/{self.model_name}:generateContent?key={api_key}",
            {
                "contents": contents,
                "generationConfig": {
                    "temperature": request_data.temperature,
                    "maxOutputTokens": request_data.max_output_tokens,
                },
            },
            {"Content-Type": "application/json"},
        )
        content_parts = (
            raw_response.get("candidates", [{}])[0]
            .get("content", {})
            .get("parts", [])
        )
        content = "\n".join(
            str(part.get("text", "")).strip() for part in content_parts if part.get("text")
        ).strip()
        return GenerationResponse(
            provider=self.provider_name,
            model=self.model_name,
            content=content,
            raw_response=raw_response,
        )


class AnthropicProvider(JSONHTTPProvider):
    """Anthropic messages adapter."""

    provider_name = "anthropic"

    def generate(self, request_data: GenerationRequest) -> GenerationResponse:
        api_key = os.environ.get(self.app_config.ai.anthropic_api_key_env)
        if not api_key:
            raise ConfigurationError(
                f"Missing environment variable: {self.app_config.ai.anthropic_api_key_env}"
            )
        raw_response = self._post_json(
            f"{self.app_config.ai.anthropic_base_url.rstrip('/')}/messages",
            {
                "model": self.model_name,
                "max_tokens": request_data.max_output_tokens,
                "temperature": request_data.temperature,
                "system": request_data.system_prompt,
                "messages": [{"role": "user", "content": request_data.prompt}],
            },
            {
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
                "Content-Type": "application/json",
            },
        )
        text_items = raw_response.get("content", [])
        content = "\n".join(
            str(item.get("text", "")).strip() for item in text_items if item.get("text")
        ).strip()
        return GenerationResponse(
            provider=self.provider_name,
            model=self.model_name,
            content=content,
            raw_response=raw_response,
        )


def create_provider(config: AppConfig) -> AIProvider:
    """Instantiate the provider configured for the current environment."""

    provider_key = config.ai.provider.strip().lower()
    providers: dict[str, type[AIProvider]] = {
        "manual": HeuristicProvider,
        "openai": OpenAIProvider,
        "groq": GroqProvider,
        "ollama": OllamaProvider,
        "gemini": GeminiProvider,
        "anthropic": AnthropicProvider,
    }
    provider_class = providers.get(provider_key)
    if provider_class is None:
        raise ConfigurationError(f"Unsupported AI provider: {config.ai.provider}")
    if provider_class is HeuristicProvider:
        return HeuristicProvider()
    return provider_class(config)
