"""Lead understanding, scoring, and prioritization."""

from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
from uuid import uuid4

from outreach_os.config import AppConfig
from outreach_os.db.connection import session
from outreach_os.models.types import LeadIntelligenceResult


def _safe_list_from_json(raw_value: str | None) -> list[str]:
    """Parse a JSON list defensively."""

    if not raw_value:
        return []
    try:
        payload = json.loads(raw_value)
    except json.JSONDecodeError:
        return []
    if isinstance(payload, list):
        return [str(item) for item in payload]
    return []


def _research_depth(row: object, config: AppConfig) -> tuple[int, list[str]]:
    """Score how much usable understanding we have for the lead."""

    score = 0
    reasons: list[str] = []
    fields = [
        ("category", 3, "Category is understood"),
        ("pricing_summary", 2, "Pricing is visible"),
        ("products_summary", 3, "Products are visible"),
        ("target_audience", 3, "Target audience is inferred"),
        ("usp", 3, "USP is inferred"),
        ("contact_info_summary", 2, "Contact path is available"),
        ("faq_summary", 2, "Support/FAQ clarity was checked"),
    ]
    max_score = config.intelligence.research_depth_weight
    for field_name, weight, reason in fields:
        value = str(row[field_name] or "").strip()
        if value and "not" not in value.lower()[:18]:
            score += weight
            reasons.append(reason)
    return min(score, max_score), reasons


def _contactability(row: object, config: AppConfig) -> tuple[int, list[str]]:
    """Score whether the lead is reachable and review-ready."""

    score = 0
    reasons: list[str] = []
    if row["email"]:
        score += 8
        reasons.append("Direct email is available")
    if row["linkedin_url"]:
        score += 6
        reasons.append("LinkedIn profile is available")
    if row["instagram_url"]:
        score += 2
        reasons.append("Instagram profile is available")
    if row["website"]:
        score += 4
        reasons.append("Website is available for manual review")
    return min(score, config.intelligence.contactability_weight), reasons


def _fit_score(row: object, config: AppConfig) -> tuple[int, list[str]]:
    """Score vertical fit for the operator's current focus."""

    score = 0
    reasons: list[str] = []
    industry = str(row["industry"] or "")
    category = str(row["category"] or "")
    if industry and industry in config.intelligence.preferred_industries:
        score = config.intelligence.fit_weight
        reasons.append(f"{industry} is in the preferred target list")
    elif industry:
        score = max(config.intelligence.fit_weight - 4, 3)
        reasons.append(f"{industry} is a viable outreach industry")
    if "Tea" in category:
        score = min(config.intelligence.fit_weight, score + 2)
        reasons.append("Tea/DTC category aligns well with consultative outreach")
    return min(score, config.intelligence.fit_weight), reasons


def _execution_score(row: object, config: AppConfig) -> tuple[int, list[str]]:
    """Score how ready this lead is for fast human execution."""

    score = 0
    reasons: list[str] = []
    if row["ecommerce_platform"] and row["ecommerce_platform"] != "Unknown":
        score += 5
        reasons.append(f"Platform identified: {row['ecommerce_platform']}")
    social_links = str(row["social_links_json"] or "")
    if social_links and social_links != "{}":
        score += 4
        reasons.append("Social links were detected")
    if row["apps_summary"]:
        score += 4
        reasons.append("Tech stack clues are available")
    if row["newsletter_summary"] and "not obvious" not in str(row["newsletter_summary"]).lower():
        score += 4
        reasons.append("Retention/email capture signal is visible")
    if row["subscription_summary"] and "detected" in str(row["subscription_summary"]).lower():
        score += 2
        reasons.append("Subscription model is visible")
    if row["contact_info_summary"] and "no clear" not in str(row["contact_info_summary"]).lower():
        score += 2
        reasons.append("Manual outreach path is clear")
    return min(score, config.intelligence.execution_weight), reasons


def _opportunity_score(row: object, config: AppConfig) -> tuple[int, list[str], list[str]]:
    """Score commercial upside from pain points and visible gaps."""

    score = 0
    reasons: list[str] = []
    pain_points = _safe_list_from_json(row["pain_points_json"])
    if pain_points:
        gained = min(12, len(pain_points) * 4)
        score += gained
        reasons.append(f"{len(pain_points)} visible pain point(s) suggest improvement potential")
    if row["social_links_json"] and str(row["social_links_json"]) != "{}":
        score += 3
        reasons.append("Public social presence suggests active brand operations")
    if row["pricing_summary"] and "no clear" not in str(row["pricing_summary"]).lower():
        score += 2
        reasons.append("Visible pricing improves audit quality")
    subscription = str(row["subscription_summary"] or "").lower()
    if subscription and "no subscription" in subscription:
        score += 4
        reasons.append("Retention gap detected")
    reviews = str(row["reviews_summary"] or "").lower()
    if reviews and "not obvious" in reviews:
        score += 4
        reasons.append("Social proof gap detected")
    trust = str(row["trust_signals_summary"] or "")
    if not trust:
        score += 2
        reasons.append("Trust signal visibility appears limited")
    confidence_score = int(row["research_confidence_score"] or 0)
    score += min(4, confidence_score // 20)
    return min(score, config.intelligence.opportunity_weight), reasons, pain_points


def _confidence_component(row: object, config: AppConfig) -> tuple[int, list[str]]:
    """Turn research confidence into a score component."""

    raw_confidence = int(row["research_confidence_score"] or 0)
    component = min(config.intelligence.confidence_weight, round(raw_confidence / 10))
    reasons = [f"Research confidence is {raw_confidence}%"] if raw_confidence else []
    return component, reasons


def _lead_temperature(score: int) -> str:
    """Map numeric score to a human-readable label."""

    if score >= 90:
        return "Hot Lead"
    if score >= 80:
        return "Warm Lead"
    if score >= 60:
        return "Watchlist Lead"
    return "Low Priority Lead"


def _priority_bucket(score: int, config: AppConfig) -> str:
    """Map score thresholds to queue priority."""

    if score >= config.intelligence.today_threshold:
        return "TODAY"
    if score >= config.intelligence.tomorrow_threshold:
        return "TOMORROW"
    if score >= config.intelligence.later_threshold:
        return "LATER"
    return "LOW"


def _recommended_angle(pain_points: list[str]) -> str:
    """Choose the sharpest outreach angle from detected pain."""

    normalized = " | ".join(pain_points).lower()
    if "retention" in normalized or "repeat-purchase" in normalized or "subscription" in normalized:
        return "Retention and repeat-purchase improvement"
    if "social proof" in normalized or "trust" in normalized:
        return "Trust-building conversion lift"
    if "bundle" in normalized:
        return "Bundles and AOV growth"
    if "faq" in normalized:
        return "Pre-purchase clarity and FAQ optimization"
    if "return" in normalized:
        return "Returns reduction and expectation-setting"
    return "Conversion and merchandising improvement"


def _recommended_cta(score: int, confidence_score: int) -> str:
    """Pick a human-friendly CTA for manual outreach."""

    if score >= 90 and confidence_score >= 70:
        return "Mini Audit"
    if score >= 80:
        return "Loom"
    if score >= 60:
        return "Quick PDF"
    return "Short Observation"


def _build_result(row: object, config: AppConfig) -> LeadIntelligenceResult:
    """Compute the intelligence output for one researched contact."""

    contactability_score, contactability_reasons = _contactability(row, config)
    research_score, research_reasons = _research_depth(row, config)
    fit_score, fit_reasons = _fit_score(row, config)
    execution_score, execution_reasons = _execution_score(row, config)
    opportunity_score, opportunity_reasons, pain_points = _opportunity_score(row, config)
    confidence_component, confidence_reasons = _confidence_component(row, config)

    signals = {
        "contactability": contactability_score,
        "research_depth": research_score,
        "fit": fit_score,
        "execution": execution_score,
        "opportunity": opportunity_score,
        "confidence": confidence_component,
    }
    total_score = min(100, sum(signals.values()))
    updated_at = datetime.now().isoformat(timespec="seconds")
    reasoning = (
        contactability_reasons
        + research_reasons
        + fit_reasons
        + execution_reasons
        + opportunity_reasons
        + confidence_reasons
    )[:10]

    return LeadIntelligenceResult(
        contact_id=str(row["contact_id"]),
        account_id=str(row["account_id"]),
        brand_name=str(row["account_name"]),
        contact_name=str(row["contact_name"]),
        score=total_score,
        priority_bucket=_priority_bucket(total_score, config),
        lead_temperature=_lead_temperature(total_score),
        recommended_angle=_recommended_angle(pain_points),
        recommended_cta=_recommended_cta(total_score, int(row["research_confidence_score"] or 0)),
        confidence_score=int(row["research_confidence_score"] or 0),
        reasoning=reasoning,
        signals=signals,
        pain_points=pain_points,
        updated_at=updated_at,
    )


def score_researched_leads(
    database_path: Path,
    config: AppConfig,
    *,
    account_id: str | None = None,
    contact_id: str | None = None,
) -> list[LeadIntelligenceResult]:
    """Score researched leads and persist their prioritization."""

    query = """
        SELECT
            contacts.id AS contact_id,
            contacts.account_id AS account_id,
            contacts.full_name AS contact_name,
            contacts.email AS email,
            contacts.linkedin_url AS linkedin_url,
            contacts.instagram_url AS instagram_url,
            accounts.name AS account_name,
            accounts.website AS website,
            research_profiles.industry AS industry,
            research_profiles.category AS category,
            research_profiles.pricing_summary AS pricing_summary,
            research_profiles.products_summary AS products_summary,
            research_profiles.target_audience AS target_audience,
            research_profiles.usp AS usp,
            research_profiles.ecommerce_platform AS ecommerce_platform,
            research_profiles.apps_summary AS apps_summary,
            research_profiles.newsletter_summary AS newsletter_summary,
            research_profiles.subscription_summary AS subscription_summary,
            research_profiles.reviews_summary AS reviews_summary,
            research_profiles.contact_info_summary AS contact_info_summary,
            research_profiles.faq_summary AS faq_summary,
            research_profiles.trust_signals_summary AS trust_signals_summary,
            research_profiles.social_links_json AS social_links_json,
            research_profiles.confidence_score AS research_confidence_score,
            COALESCE(
                (
                    SELECT json_group_array(details)
                    FROM activities
                    WHERE activities.contact_id = contacts.id
                      AND activities.type = 'pain_detected'
                ),
                '[]'
            ) AS pain_points_json
        FROM contacts
        JOIN accounts ON accounts.id = contacts.account_id
        JOIN research_profiles ON research_profiles.account_id = contacts.account_id
    """
    filters: list[str] = []
    params: list[str] = []
    if account_id:
        filters.append("contacts.account_id = ?")
        params.append(account_id)
    if contact_id:
        filters.append("contacts.id = ?")
        params.append(contact_id)
    if filters:
        query += " WHERE " + " AND ".join(filters)

    with session(database_path) as connection:
        rows = connection.execute(query, params).fetchall()
        results: list[LeadIntelligenceResult] = []
        for row in rows:
            result = _build_result(row, config)
            results.append(result)
            now_iso = result.updated_at
            existing = connection.execute(
                "SELECT id FROM lead_intelligence WHERE contact_id = ?",
                (result.contact_id,),
            ).fetchone()
            if existing:
                connection.execute(
                    """
                    UPDATE lead_intelligence
                    SET score = ?, priority_bucket = ?, lead_temperature = ?,
                        recommended_angle = ?, recommended_cta = ?, confidence_score = ?,
                        reasoning_json = ?, signals_json = ?, pain_points_json = ?, updated_at = ?
                    WHERE contact_id = ?
                    """,
                    (
                        result.score,
                        result.priority_bucket,
                        result.lead_temperature,
                        result.recommended_angle,
                        result.recommended_cta,
                        result.confidence_score,
                        json.dumps(result.reasoning, ensure_ascii=True),
                        json.dumps(result.signals, ensure_ascii=True),
                        json.dumps(result.pain_points, ensure_ascii=True),
                        now_iso,
                        result.contact_id,
                    ),
                )
            else:
                connection.execute(
                    """
                    INSERT INTO lead_intelligence (
                        id, account_id, contact_id, score, priority_bucket, lead_temperature,
                        recommended_angle, recommended_cta, confidence_score, reasoning_json,
                        signals_json, pain_points_json, created_at, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(uuid4()),
                        result.account_id,
                        result.contact_id,
                        result.score,
                        result.priority_bucket,
                        result.lead_temperature,
                        result.recommended_angle,
                        result.recommended_cta,
                        result.confidence_score,
                        json.dumps(result.reasoning, ensure_ascii=True),
                        json.dumps(result.signals, ensure_ascii=True),
                        json.dumps(result.pain_points, ensure_ascii=True),
                        now_iso,
                        now_iso,
                    ),
                )

            connection.execute(
                """
                UPDATE contacts
                SET lead_score = ?, priority = ?, updated_at = ?
                WHERE id = ?
                """,
                (result.score, result.score, now_iso, result.contact_id),
            )
            connection.execute(
                """
                UPDATE tasks
                SET priority_bucket = ?
                WHERE contact_id = ? AND status = 'pending'
                """,
                (result.priority_bucket, result.contact_id),
            )
            connection.execute(
                """
                INSERT INTO activities (id, contact_id, task_id, type, channel, details, created_at)
                VALUES (?, ?, NULL, 'scored', 'system', ?, ?)
                """,
                (
                    str(uuid4()),
                    result.contact_id,
                    f"{result.lead_temperature}: {result.score}/100 | angle={result.recommended_angle} | cta={result.recommended_cta}",
                    now_iso,
                ),
            )
        return results


def list_prioritized_leads(database_path: Path, limit: int = 20) -> list[LeadIntelligenceResult]:
    """Return the highest-priority scored leads."""

    with session(database_path) as connection:
        rows = connection.execute(
            """
            SELECT
                lead_intelligence.contact_id AS contact_id,
                lead_intelligence.account_id AS account_id,
                accounts.name AS account_name,
                contacts.full_name AS contact_name,
                lead_intelligence.score AS score,
                lead_intelligence.priority_bucket AS priority_bucket,
                lead_intelligence.lead_temperature AS lead_temperature,
                lead_intelligence.recommended_angle AS recommended_angle,
                lead_intelligence.recommended_cta AS recommended_cta,
                lead_intelligence.confidence_score AS confidence_score,
                lead_intelligence.reasoning_json AS reasoning_json,
                lead_intelligence.signals_json AS signals_json,
                lead_intelligence.pain_points_json AS pain_points_json,
                lead_intelligence.updated_at AS updated_at
            FROM lead_intelligence
            JOIN contacts ON contacts.id = lead_intelligence.contact_id
            JOIN accounts ON accounts.id = lead_intelligence.account_id
            ORDER BY
                CASE lead_intelligence.priority_bucket
                    WHEN 'TODAY' THEN 1
                    WHEN 'TOMORROW' THEN 2
                    WHEN 'LATER' THEN 3
                    ELSE 4
                END,
                lead_intelligence.score DESC,
                lead_intelligence.updated_at DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

    return [
        LeadIntelligenceResult(
            contact_id=str(row["contact_id"]),
            account_id=str(row["account_id"]),
            brand_name=str(row["account_name"]),
            contact_name=str(row["contact_name"]),
            score=int(row["score"]),
            priority_bucket=str(row["priority_bucket"]),
            lead_temperature=str(row["lead_temperature"]),
            recommended_angle=str(row["recommended_angle"]),
            recommended_cta=str(row["recommended_cta"]),
            confidence_score=int(row["confidence_score"]),
            reasoning=_safe_list_from_json(row["reasoning_json"]),
            signals=json.loads(str(row["signals_json"] or "{}")),
            pain_points=_safe_list_from_json(row["pain_points_json"]),
            updated_at=str(row["updated_at"]),
        )
        for row in rows
    ]
