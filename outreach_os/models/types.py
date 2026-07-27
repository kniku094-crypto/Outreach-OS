"""Domain types used by services and CLI rendering."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any


@dataclass(slots=True)
class ImportResult:
    """Outcome of a CSV import run."""

    imported_accounts: int = 0
    imported_contacts: int = 0
    created_tasks: int = 0
    skipped_duplicates: int = 0
    skipped_empty: int = 0
    skipped_invalid: int = 0


@dataclass(slots=True)
class QueueItem:
    """Represents a due task in the command center."""

    task_id: str
    contact_id: str
    account_name: str
    contact_name: str
    task_type: str
    status: str
    due_at: datetime | None
    lead_score: int
    priority_bucket: str
    platform: str


@dataclass(slots=True)
class PromptTemplate:
    """A loaded prompt template and its metadata."""

    name: str
    version: str
    path: str
    content: str


@dataclass(slots=True)
class GenerationRequest:
    """Request payload passed to an AI provider."""

    prompt: str
    system_prompt: str = ""
    temperature: float = 0.2
    max_output_tokens: int = 700
    metadata: dict[str, Any] | None = None


@dataclass(slots=True)
class GenerationResponse:
    """Normalized AI provider response."""

    provider: str
    model: str
    content: str
    raw_response: dict[str, Any] | None = None


@dataclass(slots=True)
class WebsiteResearchResult:
    """Normalized website research output."""

    website: str
    brand_name: str
    brand_summary: str
    industry: str
    category: str
    pricing_summary: str
    products_summary: str
    target_audience: str
    usp: str
    shipping_summary: str
    social_links: dict[str, str]
    newsletter_summary: str
    tech_stack: list[str]
    detected_platform: str
    subscription_summary: str
    reviews_summary: str
    faq_summary: str
    contact_info_summary: str
    trust_signals: list[str]
    pain_points: list[str]
    ai_summary: str
    opportunity_summary: str
    confidence_score: int
    source_excerpt: str


@dataclass(slots=True)
class LeadIntelligenceResult:
    """Lead scoring and prioritization output."""

    contact_id: str
    account_id: str
    brand_name: str
    contact_name: str
    score: int
    priority_bucket: str
    lead_temperature: str
    recommended_angle: str
    recommended_cta: str
    confidence_score: int
    reasoning: list[str]
    signals: dict[str, int]
    pain_points: list[str]
    updated_at: str


@dataclass(slots=True)
class MemoryItem:
    """A user-confirmed memory attached to a contact."""

    id: str
    contact_id: str
    memory_type: str
    memory_text: str
    source: str
    confidence_score: int
    valid_until: str | None
    created_at: str
    updated_at: str


@dataclass(slots=True)
class StrategyDecision:
    """Explainable strategy output produced before draft generation."""

    id: str
    contact_id: str
    account_id: str
    primary_pain: str
    secondary_pain: str
    recommended_angle: str
    tone: str
    cta: str
    confidence: int
    reasoning: list[str]
    objections: list[str]
    provider: str
    prompt_version: str
    input_signature: str
    cache_hit: bool
    created_at: str


@dataclass(slots=True)
class DraftQualityResult:
    """Post-generation quality assessment for one draft."""

    score: int
    passed: bool
    findings: list[str]
    checks: dict[str, bool]
    confidence: int
    recommendation: str


@dataclass(slots=True)
class DraftAsset:
    """One immutable generated draft version."""

    id: str
    contact_id: str
    draft_type: str
    provider: str
    prompt_version: str
    version_number: int
    message: str
    subject: str
    status: str
    confidence_score: int
    quality_score: int
    cta: str
    tone: str
    explanation: list[str]
    original_message: str
    edited_message: str
    diff_summary: str
    created_at: str
    approved_at: str | None
    approved_by: str | None
    used_at: str | None
