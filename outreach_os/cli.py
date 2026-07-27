"""Command-line interface for Outreach OS."""

from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path
from typing import Any

from outreach_os import __version__
from outreach_os.config import discover_project_root, load_config, save_config, update_config_value
from outreach_os.db.schema import initialize_database
from outreach_os.exceptions import ConfigurationError, DatabaseError, OutreachOSError, ValidationError
from outreach_os.services.bootstrap import initialize_project
from outreach_os.services.doctor import run_doctor
from outreach_os.services.importer import import_csv
from outreach_os.services.intelligence.scorer import list_prioritized_leads, score_researched_leads
from outreach_os.services.queue import get_today_queue
from outreach_os.services.research.website import research_website
from outreach_os.services.tasks import mark_task_done
from outreach_os.utils.console import fmt_datetime, print_header, print_status, render_table, style, Color
from outreach_os.utils.files import backup_file
from outreach_os.utils.logging import setup_logging


def build_parser() -> argparse.ArgumentParser:
    """Construct the CLI parser."""

    parser = argparse.ArgumentParser(prog="outreach", description="Outreach OS local command center.")
    parser.add_argument("--debug", action="store_true", help="Enable debug logging.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")

    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("init", help="Create config, folders, templates, and database.")
    subparsers.add_parser("doctor", help="Validate local setup and dependencies.")
    subparsers.add_parser("backup", help="Create a database backup.")

    config_parser = subparsers.add_parser("config", help="Show or update config values.")
    config_subparsers = config_parser.add_subparsers(dest="config_command", required=True)
    config_subparsers.add_parser("show", help="Print the current config.")
    config_set = config_subparsers.add_parser("set", help="Update one config value.")
    config_set.add_argument("key", help="Dotted key path, e.g. reminders.timezone")
    config_set.add_argument("value", help="New value")

    import_parser = subparsers.add_parser("import", help="Import leads from CSV.")
    import_parser.add_argument("csv_path", help="Path to the CSV file.")

    research_parser = subparsers.add_parser("research", help="Research a website and save the findings.")
    research_parser.add_argument("website", help="Website URL or domain.")
    research_parser.add_argument("--account-id", default=None, help="Optional existing account ID.")
    research_parser.add_argument("--no-save", action="store_true", help="Do not write results into the CRM.")
    research_parser.add_argument("--json", action="store_true", help="Print raw JSON instead of a table.")

    score_parser = subparsers.add_parser("score", help="Score researched leads and update priority.")
    score_parser.add_argument("--all", action="store_true", help="Score every researched lead.")
    score_parser.add_argument("--account-id", default=None, help="Score contacts under one account.")
    score_parser.add_argument("--contact-id", default=None, help="Score one contact.")
    score_parser.add_argument("--json", action="store_true", help="Print raw JSON output.")

    prioritize_parser = subparsers.add_parser("prioritize", help="Show highest-priority scored leads.")
    prioritize_parser.add_argument("--limit", type=int, default=20, help="Maximum leads to show.")

    today_parser = subparsers.add_parser("today", help="Show today's pending queue.")
    today_parser.add_argument("--limit", type=int, default=20, help="Maximum tasks to show.")

    done_parser = subparsers.add_parser("done", help="Mark a task outcome after human action.")
    done_parser.add_argument("task_id", help="Task ID")
    done_parser.add_argument(
        "--outcome",
        default="done",
        help="done|sent|replied|meeting|won|lost|skipped",
    )
    done_parser.add_argument("--note", default="", help="Optional note for the activity log.")

    return parser


def resolve_runtime(debug: bool) -> tuple[Path, Any]:
    """Load config, root, and logger for standard commands."""

    root = discover_project_root()
    config = load_config(root)
    initialize_database(root / config.paths.database)
    setup_logging(root / config.paths.logs_dir, debug=debug)
    return root, config


def handle_init() -> int:
    """Bootstrap the local project."""

    root, config = initialize_project()
    print_header("Outreach OS Initialized", str(root))
    print_status("success", f"Database ready at {root / config.paths.database}", "success")
    print_status("success", "Config and starter templates created.", "success")
    return 0


def handle_doctor(debug: bool) -> int:
    """Run environment diagnostics."""

    root, config = resolve_runtime(debug)
    checks = run_doctor(root, config)
    print_header("Doctor", "Local setup validation")
    rows: list[list[str]] = []
    failures = 0
    for check in checks:
        badge = style("OK", Color.GREEN, Color.BOLD) if check.ok else style("FAIL", Color.RED, Color.BOLD)
        rows.append([check.name, badge, check.detail])
        failures += 0 if check.ok else 1
    render_table(["Check", "Status", "Detail"], rows)
    if failures:
        print_status("warning", f"{failures} checks need attention.", "warning")
        return 1
    print_status("success", "All checks passed.", "success")
    return 0


def handle_config_show(debug: bool) -> int:
    """Print the config."""

    _, config = resolve_runtime(debug)
    print(json.dumps(config.to_dict(), indent=2))
    return 0


def handle_config_set(key: str, value: str, debug: bool) -> int:
    """Update a config key."""

    root, config = resolve_runtime(debug)
    updated = update_config_value(config, key, value)
    save_config(updated, root)
    print_status("success", f"Updated {key} = {value}", "success")
    return 0


def handle_import(csv_path: str, debug: bool) -> int:
    """Run CSV import."""

    root, config = resolve_runtime(debug)
    source = Path(csv_path).expanduser()
    if not source.is_absolute():
        source = (Path.cwd() / source).resolve()
    result = import_csv(source, root / config.paths.database, config)
    print_header("Import Complete", str(source))
    render_table(
        ["Metric", "Value"],
        [
            ["Accounts in CRM", str(result.imported_accounts)],
            ["New Contacts", str(result.imported_contacts)],
            ["Tasks Created", str(result.created_tasks)],
            ["Duplicates Skipped", str(result.skipped_duplicates)],
            ["Empty Rows Skipped", str(result.skipped_empty)],
            ["Invalid Rows Skipped", str(result.skipped_invalid)],
        ],
    )
    return 0


def handle_research(website: str, account_id: str | None, no_save: bool, as_json: bool, debug: bool) -> int:
    """Run the website research engine."""

    root, config = resolve_runtime(debug)
    database_path = root / config.paths.database
    research, resolved_account_id = research_website(
        website=website,
        config=config,
        project_root=root,
        database_path=database_path,
        account_id=account_id,
        save=not no_save,
    )
    if as_json:
        print(json.dumps(asdict(research), indent=2, ensure_ascii=True))
        return 0

    print_header("Research Summary", research.brand_name)
    render_table(
        ["Field", "Value"],
        [
            ["Website", research.website],
            ["Industry", research.industry],
            ["Category", research.category],
            ["Pricing", research.pricing_summary],
            ["Products", research.products_summary],
            ["Target Audience", research.target_audience],
            ["USP", research.usp],
            ["Platform", research.detected_platform],
            ["Tech Stack", ", ".join(research.tech_stack) or "None detected"],
            ["Newsletter", research.newsletter_summary],
            ["Subscription", research.subscription_summary],
            ["Reviews", research.reviews_summary],
            ["FAQ", research.faq_summary],
            ["Contact Info", research.contact_info_summary],
            ["Trust Signals", ", ".join(research.trust_signals) or "None detected"],
            ["Pain Points", "; ".join(research.pain_points) or "No strong pain points"],
            ["Opportunity", research.opportunity_summary],
        ],
    )
    print()
    print(style("AI Summary", Color.BOLD, Color.CYAN))
    print(research.ai_summary)
    if resolved_account_id:
        scored = score_researched_leads(
            database_path,
            config,
            account_id=resolved_account_id,
        )
        print_status("success", f"Research saved to account {resolved_account_id}", "success")
        if scored:
            print_status(
                "info",
                f"Intelligence refreshed for {len(scored)} contact(s) under this account.",
                "info",
            )
    return 0


def handle_score(
    score_all: bool,
    account_id: str | None,
    contact_id: str | None,
    as_json: bool,
    debug: bool,
) -> int:
    """Run the lead intelligence engine."""

    root, config = resolve_runtime(debug)
    if not score_all and not account_id and not contact_id:
        raise ValidationError("Use --all, --account-id, or --contact-id with `score`.")
    results = score_researched_leads(
        root / config.paths.database,
        config,
        account_id=account_id,
        contact_id=contact_id,
    )
    if as_json:
        print(json.dumps([asdict(item) for item in results], indent=2, ensure_ascii=True))
        return 0
    print_header("Lead Intelligence", f"{len(results)} contact(s) scored")
    if not results:
        print_status("warning", "No researched contacts matched the requested filters.", "warning")
        return 0
    render_table(
        ["Brand", "Founder", "Score", "Priority", "Temperature", "Angle", "CTA"],
        [
            [
                item.brand_name,
                item.contact_name,
                str(item.score),
                item.priority_bucket,
                item.lead_temperature,
                item.recommended_angle,
                item.recommended_cta,
            ]
            for item in results
        ],
    )
    return 0


def handle_prioritize(limit: int, debug: bool) -> int:
    """Show the current best leads to work first."""

    root, config = resolve_runtime(debug)
    leads = list_prioritized_leads(root / config.paths.database, limit=limit)
    print_header("Prioritized Leads", f"{len(leads)} scored lead(s)")
    if not leads:
        print_status("info", "No scored leads yet. Run `python -m outreach_os score --all` first.", "info")
        return 0
    render_table(
        ["Brand", "Founder", "Score", "Priority", "Angle", "CTA", "Confidence"],
        [
            [
                item.brand_name,
                item.contact_name,
                str(item.score),
                item.priority_bucket,
                item.recommended_angle,
                item.recommended_cta,
                f"{item.confidence_score}%",
            ]
            for item in leads
        ],
    )
    return 0


def handle_today(limit: int, debug: bool) -> int:
    """Show today's queue."""

    root, config = resolve_runtime(debug)
    queue = get_today_queue(root / config.paths.database, limit=limit)
    print_header("Today's Queue", f"{len(queue)} task(s) due")
    if not queue:
        print_status("info", "No tasks due right now.", "info")
        return 0
    render_table(
        ["Task ID", "Brand", "Founder", "Type", "Score", "Priority", "Due"],
        [
            [
                item.task_id[:8],
                item.account_name,
                item.contact_name,
                item.task_type,
                str(item.lead_score),
                item.priority_bucket,
                fmt_datetime(item.due_at),
            ]
            for item in queue
        ],
    )
    print_status("info", "Human reviews, human sends, AI remembers.", "info")
    return 0


def handle_done(task_id: str, outcome: str, note: str, debug: bool) -> int:
    """Mark a task as complete after explicit human action."""

    root, config = resolve_runtime(debug)
    mark_task_done(root / config.paths.database, task_id, outcome, config, note)
    print_status("success", f"Task {task_id} marked as {outcome}.", "success")
    if outcome.lower() == "sent":
        print_status("info", "A manual follow-up reminder was scheduled automatically.", "info")
    return 0


def handle_backup(debug: bool) -> int:
    """Create a backup of the SQLite database."""

    root, config = resolve_runtime(debug)
    database_path = root / config.paths.database
    target = backup_file(database_path, root / config.paths.backup_dir)
    print_status("success", f"Backup created at {target}", "success")
    return 0


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""

    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "init":
            return handle_init()
        if args.command == "doctor":
            return handle_doctor(args.debug)
        if args.command == "config":
            if args.config_command == "show":
                return handle_config_show(args.debug)
            if args.config_command == "set":
                return handle_config_set(args.key, args.value, args.debug)
        if args.command == "import":
            return handle_import(args.csv_path, args.debug)
        if args.command == "research":
            return handle_research(
                args.website,
                args.account_id,
                args.no_save,
                args.json,
                args.debug,
            )
        if args.command == "score":
            return handle_score(
                args.all,
                args.account_id,
                args.contact_id,
                args.json,
                args.debug,
            )
        if args.command == "prioritize":
            return handle_prioritize(args.limit, args.debug)
        if args.command == "today":
            return handle_today(args.limit, args.debug)
        if args.command == "done":
            return handle_done(args.task_id, args.outcome, args.note, args.debug)
        if args.command == "backup":
            return handle_backup(args.debug)
    except (ConfigurationError, DatabaseError, ValidationError) as exc:
        print_status("error", str(exc), "error")
        return 2
    except OutreachOSError as exc:
        print_status("error", str(exc), "error")
        return 2

    parser.print_help()
    return 1
