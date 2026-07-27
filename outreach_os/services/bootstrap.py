"""Project bootstrapping services."""

from __future__ import annotations

from pathlib import Path

from outreach_os.config import AppConfig, PathConfig, discover_project_root, save_config
from outreach_os.db.schema import initialize_database
from outreach_os.utils.files import ensure_directories


DEFAULT_TEMPLATE_FILES = {
    "templates/prompts/research/v1.md": (
        "Analyze the public website for {brand_name} ({website}).\n"
        "Return a concise summary using only public evidence and clearly label estimates.\n\n"
        "Brand summary: {brand_summary}\n"
        "Industry: {industry}\n"
        "Category: {category}\n"
        "Pricing: {pricing}\n"
        "Products: {products}\n"
        "Target audience: {target_audience}\n"
        "USP: {usp}\n"
        "Shipping: {shipping}\n"
        "Social links: {social_links}\n"
        "Newsletter: {newsletter}\n"
        "Tech stack: {tech_stack}\n"
        "Detected platform: {platform}\n"
        "Subscription: {subscription}\n"
        "Reviews: {reviews}\n"
        "FAQ: {faq}\n"
        "Contact info: {contact_info}\n"
        "Trust signals: {trust_signals}\n"
        "Pain points: {pain_points}\n"
        "Opportunity estimate: {opportunity_summary}\n"
        "Confidence: {confidence_score}%\n"
        "Common terms: {common_terms}\n"
        "Source excerpt: {source_excerpt}\n\n"
        "Write a short AI summary for outreach research.\n"
    ),
    "templates/prompts/linkedin/v1.md": (
        "Write a concise LinkedIn message for {brand_name} using the research summary.\n"
    ),
    "templates/prompts/email/v1.md": (
        "Write a concise outreach email for {brand_name} with a relevant subject line.\n"
    ),
    "templates/prompts/followup/v1.md": (
        "Write a follow-up message for {brand_name} that references the prior outreach naturally.\n"
    ),
    "templates/prompts/loom/v1.md": (
        "Create Loom talking points for {brand_name} using pain points and opportunity estimate.\n"
    ),
    "templates/prompts/summary/v1.md": (
        "Summarize recent outreach performance and suggest a practical next-week focus.\n"
    ),
    "templates/prompts/intelligence/v1.md": (
        "Summarize why {brand_name} is a {lead_temperature} lead.\n"
        "Use only these facts: industry={industry}, category={category}, score={score}, "
        "pain_points={pain_points}, opportunity={opportunity_summary}, confidence={confidence_score}.\n"
    ),
    "templates/linkedin/day0_v1.txt": (
        "Hi {founder_name},\n\n"
        "I spent time reviewing {brand_name}. I noticed {observation}.\n"
        "I have one idea that could help improve {focus_area}. Happy to share it if useful.\n"
    ),
    "templates/emails/day0_v1.txt": (
        "Subject: Quick idea for {brand_name}\n\n"
        "Hi {founder_name},\n\n"
        "I reviewed {brand_name} and spotted {observation}. I put together one actionable recommendation.\n"
        "If you're open, I can send it over.\n"
    ),
    "templates/followups/day2_v1.txt": (
        "Hi {founder_name},\n\n"
        "Circling back in case this slipped through. The idea I mentioned for {brand_name} is still relevant.\n"
        "Happy to send a short breakdown if helpful.\n"
    ),
    "templates/reports/weekly_summary_v1.txt": (
        "Weekly Summary\n"
        "- Prepared: {prepared_count}\n"
        "- Sent: {sent_count}\n"
        "- Replies: {reply_count}\n"
        "- Meetings: {meeting_count}\n"
    ),
}


def initialize_project(project_root: Path | None = None) -> tuple[Path, AppConfig]:
    """Create folders, config, templates, and database."""

    root = discover_project_root(project_root)
    config = AppConfig(paths=PathConfig())
    ensure_directories(
        [
            root / "data",
            root / "data" / "imports",
            root / "data" / "exports",
            root / "data" / "backups",
            root / "logs",
            root / "reports",
            root / "assets",
            root / "templates" / "prompts",
            root / "templates" / "prompts" / "research",
            root / "templates" / "prompts" / "linkedin",
            root / "templates" / "prompts" / "email",
            root / "templates" / "prompts" / "followup",
            root / "templates" / "prompts" / "loom",
            root / "templates" / "prompts" / "summary",
            root / "templates" / "prompts" / "intelligence",
            root / "templates" / "emails",
            root / "templates" / "linkedin",
            root / "templates" / "followups",
            root / "templates" / "reports",
            root / "scripts",
            root / "tests",
        ]
    )
    for relative_path, content in DEFAULT_TEMPLATE_FILES.items():
        path = root / relative_path
        if not path.exists():
            path.write_text(content, encoding="utf-8")

    save_config(config, root)
    initialize_database(root / config.paths.database)
    return root, config
