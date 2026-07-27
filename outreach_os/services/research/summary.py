"""Summarization, pain detection, and persistence for website research."""

from __future__ import annotations

from dataclasses import asdict
from datetime import datetime
import json
from pathlib import Path
from uuid import uuid4

from outreach_os.config import AppConfig
from outreach_os.db.connection import session
from outreach_os.models.types import GenerationRequest, WebsiteResearchResult
from outreach_os.services.ai.base import AIProvider
from outreach_os.services.prompts import PromptManager
from outreach_os.services.research.extractor import (
    ExtractedWebsiteData,
    build_source_excerpt,
    common_terms,
    infer_industry_and_category,
    infer_target_audience,
    infer_usp,
    summarize_contact_info,
    summarize_faq,
    summarize_newsletter,
    summarize_pricing,
    summarize_products,
    summarize_reviews,
    summarize_shipping,
)


def detect_pain_points(extracted: ExtractedWebsiteData) -> list[str]:
    """Infer likely commercial pain points from missing or weak signals."""

    pain_points: list[str] = []
    text = extracted.visible_text.lower()
    if not extracted.subscription_detected:
        pain_points.append("No subscription or repeat-purchase hook detected")
    if not extracted.faq_detected:
        pain_points.append("FAQ depth may be weak")
    if not extracted.reviews_detected:
        pain_points.append("Social proof looks limited")
    if "bundle" not in text and "gift box" not in text:
        pain_points.append("Bundles or merchandising packs are not obvious")
    if "return" not in text:
        pain_points.append("Returns policy visibility may be weak")
    if not extracted.trust_signals:
        pain_points.append("Trust signals are light on the scanned page")
    if extracted.detected_platform == "Unknown":
        pain_points.append("Tech stack visibility is low, which may limit optimization clues")
    return pain_points[:5]


def build_opportunity_summary(
    extracted: ExtractedWebsiteData,
    category: str,
    pain_points: list[str],
) -> tuple[str, int]:
    """Estimate brand size and revenue-leakage opportunity from public signals."""

    confidence = 45
    if extracted.prices:
        confidence += 10
    if extracted.reviews_detected:
        confidence += 10
    if extracted.newsletter_detected:
        confidence += 8
    if extracted.subscription_detected:
        confidence += 8
    if extracted.detected_platform != "Unknown":
        confidence += 10
    if extracted.social_links:
        confidence += 5
    confidence = min(confidence, 85)

    monthly_orders = "1,000-2,500/month"
    if extracted.subscription_detected and extracted.reviews_detected:
        monthly_orders = "4,000-8,000/month"
    elif extracted.newsletter_detected or len(extracted.social_links) >= 2:
        monthly_orders = "2,500-5,000/month"

    likely_return_rate = "3-5%"
    if "Apparel" in category or "Fashion" in category:
        likely_return_rate = "8-15%"
    elif "Tea" in category or "Supplements" in category:
        likely_return_rate = "4-8%"

    revenue_leakage = "Potential revenue leakage estimate: modest but worth validating."
    if pain_points:
        revenue_leakage = (
            "Potential revenue leakage estimate: meaningful upside may exist across returns, trust, or repeat purchases."
        )
    summary = (
        f"Estimated brand size: {monthly_orders}. "
        f"Likely return rate estimate: {likely_return_rate}. "
        f"{revenue_leakage} Confidence: {confidence}%."
    )
    return summary, confidence


def build_research_result(
    extracted: ExtractedWebsiteData,
    ai_provider: AIProvider,
    prompt_manager: PromptManager,
    config: AppConfig,
) -> WebsiteResearchResult:
    """Transform extracted signals into the normalized research output."""

    industry, category = infer_industry_and_category(
        f"{extracted.title} {extracted.description} {extracted.visible_text}"
    )
    pain_points = detect_pain_points(extracted)
    opportunity_summary, confidence_score = build_opportunity_summary(
        extracted,
        category,
        pain_points,
    )
    brand_summary = extracted.description or extracted.title or extracted.brand_name
    research = WebsiteResearchResult(
        website=extracted.website,
        brand_name=extracted.brand_name,
        brand_summary=brand_summary[:220],
        industry=industry,
        category=category,
        pricing_summary=summarize_pricing(extracted.prices),
        products_summary=summarize_products(
            extracted.headings,
            extracted.description,
            extracted.visible_text,
        ),
        target_audience=infer_target_audience(extracted.visible_text),
        usp=infer_usp(extracted.headings, extracted.visible_text),
        shipping_summary=summarize_shipping(extracted),
        social_links=extracted.social_links,
        newsletter_summary=summarize_newsletter(extracted),
        tech_stack=extracted.tech_stack,
        detected_platform=extracted.detected_platform,
        subscription_summary=(
            "Subscription messaging detected"
            if extracted.subscription_detected
            else "No subscription messaging detected"
        ),
        reviews_summary=summarize_reviews(extracted),
        faq_summary=summarize_faq(extracted),
        contact_info_summary=summarize_contact_info(extracted),
        trust_signals=extracted.trust_signals,
        pain_points=pain_points,
        ai_summary="",
        opportunity_summary=opportunity_summary,
        confidence_score=confidence_score,
        source_excerpt=build_source_excerpt(extracted.visible_text),
    )

    context = {
        "brand_name": research.brand_name,
        "website": research.website,
        "brand_summary": research.brand_summary,
        "industry": research.industry,
        "category": research.category,
        "pricing": research.pricing_summary,
        "products": research.products_summary,
        "target_audience": research.target_audience,
        "usp": research.usp,
        "shipping": research.shipping_summary,
        "social_links": json.dumps(research.social_links, ensure_ascii=True),
        "newsletter": research.newsletter_summary,
        "tech_stack": ", ".join(research.tech_stack) or "None detected",
        "platform": research.detected_platform,
        "subscription": research.subscription_summary,
        "reviews": research.reviews_summary,
        "faq": research.faq_summary,
        "contact_info": research.contact_info_summary,
        "trust_signals": ", ".join(research.trust_signals) or "None detected",
        "pain_points": ", ".join(research.pain_points) or "No strong pain signals detected",
        "opportunity_summary": research.opportunity_summary,
        "confidence_score": research.confidence_score,
        "common_terms": ", ".join(common_terms(extracted.visible_text)),
        "source_excerpt": research.source_excerpt,
    }
    prompt = prompt_manager.render("research", context, version=config.ai.prompt_version)
    response = ai_provider.generate(
        GenerationRequest(
            prompt=prompt,
            system_prompt=(
                "You are a careful B2B outreach research analyst. "
                "Use only public-site evidence and clearly signal estimates."
            ),
            temperature=config.ai.temperature,
            max_output_tokens=config.ai.max_output_tokens,
            metadata={"research": research},
        )
    )
    research.ai_summary = response.content.strip() or (
        "AI summary unavailable. Review the extracted signals manually."
    )
    return research


def persist_research_result(
    database_path: Path,
    research: WebsiteResearchResult,
    account_id: str | None = None,
) -> str:
    """Save or update the research profile and return the account id."""

    now_iso = datetime.now().isoformat(timespec="seconds")
    with session(database_path) as connection:
        resolved_account_id = account_id
        if resolved_account_id is None:
            row = connection.execute(
                "SELECT id FROM accounts WHERE website = ?",
                (research.website,),
            ).fetchone()
            if row is not None:
                resolved_account_id = str(row["id"])

        if resolved_account_id is None:
            resolved_account_id = str(uuid4())
            connection.execute(
                """
                INSERT INTO accounts (id, name, website, country, status, created_at, updated_at)
                VALUES (?, ?, ?, NULL, 'researched', ?, ?)
                """,
                (
                    resolved_account_id,
                    research.brand_name,
                    research.website,
                    now_iso,
                    now_iso,
                ),
            )
        else:
            connection.execute(
                """
                UPDATE accounts
                SET name = COALESCE(NULLIF(?, ''), name),
                    website = COALESCE(NULLIF(?, ''), website),
                    updated_at = ?
                WHERE id = ?
                """,
                (research.brand_name, research.website, now_iso, resolved_account_id),
            )

        existing = connection.execute(
            "SELECT id FROM research_profiles WHERE account_id = ?",
            (resolved_account_id,),
        ).fetchone()
        payload = (
            research.brand_summary,
            research.industry,
            research.category,
            research.pricing_summary,
            research.products_summary,
            ", ".join(research.tech_stack),
            research.reviews_summary,
            research.shipping_summary,
            research.subscription_summary,
            json.dumps(research.social_links, ensure_ascii=True),
            research.ai_summary,
            research.website,
            now_iso,
            research.target_audience,
            research.usp,
            research.newsletter_summary,
            research.detected_platform,
            research.faq_summary,
            research.contact_info_summary,
            ", ".join(research.trust_signals),
            research.opportunity_summary,
            research.confidence_score,
            now_iso,
            resolved_account_id,
        )
        if existing:
            connection.execute(
                """
                UPDATE research_profiles
                SET brand_summary = ?, industry = ?, category = ?, pricing_summary = ?,
                    products_summary = ?, apps_summary = ?, reviews_summary = ?,
                    shipping_summary = ?, subscription_summary = ?, social_links_json = ?,
                    ai_summary = ?, raw_source_url = ?, last_researched_at = ?,
                    target_audience = ?, usp = ?, newsletter_summary = ?,
                    ecommerce_platform = ?, faq_summary = ?, contact_info_summary = ?,
                    trust_signals_summary = ?, opportunity_summary = ?, confidence_score = ?,
                    updated_at = ?
                WHERE account_id = ?
                """,
                payload,
            )
        else:
            connection.execute(
                """
                INSERT INTO research_profiles (
                    id, account_id, brand_summary, industry, category, pricing_summary,
                    products_summary, apps_summary, reviews_summary, shipping_summary,
                    subscription_summary, social_links_json, ai_summary, raw_source_url,
                    last_researched_at, created_at, updated_at, target_audience, usp,
                    newsletter_summary, ecommerce_platform, faq_summary,
                    contact_info_summary, trust_signals_summary, opportunity_summary,
                    confidence_score
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(uuid4()),
                    resolved_account_id,
                    research.brand_summary,
                    research.industry,
                    research.category,
                    research.pricing_summary,
                    research.products_summary,
                    ", ".join(research.tech_stack),
                    research.reviews_summary,
                    research.shipping_summary,
                    research.subscription_summary,
                    json.dumps(research.social_links, ensure_ascii=True),
                    research.ai_summary,
                    research.website,
                    now_iso,
                    now_iso,
                    now_iso,
                    research.target_audience,
                    research.usp,
                    research.newsletter_summary,
                    research.detected_platform,
                    research.faq_summary,
                    research.contact_info_summary,
                    ", ".join(research.trust_signals),
                    research.opportunity_summary,
                    research.confidence_score,
                ),
            )
        contact_rows = connection.execute(
            "SELECT id FROM contacts WHERE account_id = ?",
            (resolved_account_id,),
        ).fetchall()
        for pain_point in research.pain_points:
            for contact_row in contact_rows:
                already_logged = connection.execute(
                    """
                    SELECT 1 FROM activities
                    WHERE contact_id = ?
                      AND type = 'pain_detected'
                      AND details = ?
                    LIMIT 1
                    """,
                    (str(contact_row["id"]), pain_point),
                ).fetchone()
                if already_logged:
                    continue
                connection.execute(
                    """
                    INSERT INTO activities (id, contact_id, task_id, type, channel, details, created_at)
                    VALUES (?, ?, NULL, 'pain_detected', 'system', ?, ?)
                    """,
                    (str(uuid4()), str(contact_row["id"]), pain_point, now_iso),
                )
        return resolved_account_id
