"""Fetch, analyze, and optionally persist website research."""

from __future__ import annotations

from pathlib import Path
from urllib import error, request

from outreach_os.config import AppConfig
from outreach_os.db.schema import initialize_database
from outreach_os.exceptions import ValidationError
from outreach_os.models.types import WebsiteResearchResult
from outreach_os.services.ai.providers import create_provider
from outreach_os.services.prompts import PromptManager
from outreach_os.services.research.extractor import extract_website_data
from outreach_os.services.research.summary import build_research_result, persist_research_result


USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36 OutreachOS/0.1"
)


def fetch_website_html(website: str, timeout_seconds: int) -> str:
    """Fetch website HTML for research."""

    normalized_url = website if website.startswith(("http://", "https://")) else f"https://{website}"
    http_request = request.Request(
        normalized_url,
        headers={"User-Agent": USER_AGENT},
        method="GET",
    )
    try:
        with request.urlopen(http_request, timeout=timeout_seconds) as response:
            content_type = response.headers.get("Content-Type", "")
            if "text/html" not in content_type and "application/xhtml+xml" not in content_type:
                raise ValidationError(f"Unsupported content type for research: {content_type}")
            return response.read().decode("utf-8", errors="replace")
    except error.URLError as exc:
        raise ValidationError(
            f"Unable to fetch website `{normalized_url}`. Check the URL and network access."
        ) from exc


def research_website(
    website: str,
    config: AppConfig,
    project_root: Path,
    database_path: Path | None = None,
    account_id: str | None = None,
    save: bool = True,
    html_override: str | None = None,
) -> tuple[WebsiteResearchResult, str | None]:
    """Run full website research and optionally persist the result."""

    html = html_override or fetch_website_html(website, config.ai.request_timeout_seconds)
    extracted = extract_website_data(website, html)
    prompt_manager = PromptManager(project_root, config)
    provider = create_provider(config)
    research = build_research_result(extracted, provider, prompt_manager, config)

    resolved_account_id: str | None = None
    if save:
        if database_path is None:
            raise ValidationError("database_path is required when save=True")
        initialize_database(database_path)
        resolved_account_id = persist_research_result(database_path, research, account_id=account_id)
    return research, resolved_account_id
