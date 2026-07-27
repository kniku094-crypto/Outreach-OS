"""Task lifecycle management."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from pathlib import Path
import sqlite3
from zoneinfo import ZoneInfo
from uuid import uuid4

from outreach_os.config import AppConfig
from outreach_os.db.connection import session
from outreach_os.exceptions import ValidationError


VALID_OUTCOMES = {"sent", "replied", "meeting", "won", "lost", "skipped", "done"}


def parse_clock(value: str) -> time:
    """Parse an HH:MM time string."""

    hours, minutes = value.split(":", maxsplit=1)
    return time(hour=int(hours), minute=int(minutes))


def next_business_datetime(start: datetime, days: int, config: AppConfig) -> datetime:
    """Calculate the next valid follow-up datetime."""

    timezone = ZoneInfo(config.reminders.timezone)
    local_dt = start.astimezone(timezone)
    followup_date = local_dt.date() + timedelta(days=days)
    holidays = {date.fromisoformat(value) for value in config.reminders.holidays}

    while config.reminders.business_days_only and (
        followup_date.weekday() >= 5 or followup_date in holidays
    ):
        followup_date += timedelta(days=1)

    clock = parse_clock(config.reminders.working_hours_start)
    return datetime.combine(followup_date, clock, timezone)


def create_followup_task(
    connection: sqlite3.Connection,
    contact_id: str,
    scheduled_for_iso: str,
    timezone: str,
    created_at: str,
) -> str:
    """Create a pending follow-up task."""

    task_id = str(uuid4())
    connection.execute(
        """
        INSERT INTO tasks (
            id, contact_id, campaign_id, type, title, description, status,
            due_at, priority_bucket, platform, created_at
        )
        VALUES (?, ?, NULL, 'follow_up', 'Manual follow-up review', ?, 'pending', ?, 'TODAY', 'manual', ?)
        """,
        (
            task_id,
            contact_id,
            "AI scheduled this reminder. Human must decide whether to send the follow-up.",
            scheduled_for_iso,
            created_at,
        ),
    )
    connection.execute(
        """
        INSERT INTO follow_ups (
            id, contact_id, task_id, scheduled_for, reason, status, timezone,
            business_day_only, created_at, updated_at
        )
        VALUES (?, ?, ?, ?, 'Post-send reminder', 'pending', ?, 1, ?, ?)
        """,
        (str(uuid4()), contact_id, task_id, scheduled_for_iso, timezone, created_at, created_at),
    )
    return task_id


def mark_task_done(
    database_path: Path,
    task_id: str,
    outcome: str,
    config: AppConfig,
    note: str = "",
) -> None:
    """Mark a task done, log the action, and schedule follow-up when relevant."""

    normalized_outcome = outcome.lower()
    if normalized_outcome not in VALID_OUTCOMES:
        raise ValidationError(f"Unsupported outcome `{outcome}`.")

    completed_at = datetime.now(ZoneInfo(config.reminders.timezone))
    completed_at_iso = completed_at.isoformat(timespec="seconds")

    with session(database_path) as connection:
        task = connection.execute(
            "SELECT id, contact_id, status FROM tasks WHERE id = ?",
            (task_id,),
        ).fetchone()
        if task is None:
            raise ValidationError(f"Task not found: {task_id}")
        if str(task["status"]) == "completed":
            raise ValidationError(f"Task already completed: {task_id}")

        contact_id = str(task["contact_id"])
        connection.execute(
            "UPDATE tasks SET status = 'completed', completed_at = ? WHERE id = ?",
            (completed_at_iso, task_id),
        )
        connection.execute(
            """
            INSERT INTO activities (id, contact_id, task_id, type, channel, details, created_at)
            VALUES (?, ?, ?, ?, 'manual', ?, ?)
            """,
            (
                str(uuid4()),
                contact_id,
                task_id,
                normalized_outcome,
                note or f"Human confirmed outcome: {normalized_outcome}",
                completed_at_iso,
            ),
        )

        update_contact_after_outcome(connection, contact_id, normalized_outcome, completed_at_iso)

        if normalized_outcome == "sent":
            followup_dt = next_business_datetime(
                completed_at,
                config.reminders.default_followup_days,
                config,
            )
            followup_iso = followup_dt.isoformat(timespec="seconds")
            create_followup_task(
                connection,
                contact_id,
                followup_iso,
                config.reminders.timezone,
                completed_at_iso,
            )
            connection.execute(
                "UPDATE contacts SET next_followup_at = ?, updated_at = ? WHERE id = ?",
                (followup_iso, completed_at_iso, contact_id),
            )


def update_contact_after_outcome(
    connection: sqlite3.Connection,
    contact_id: str,
    outcome: str,
    completed_at_iso: str,
) -> None:
    """Update contact stage based on a confirmed human outcome."""

    stage_map = {
        "sent": "contacted",
        "replied": "engaged",
        "meeting": "meeting_booked",
        "won": "won",
        "lost": "lost",
        "skipped": "paused",
        "done": "prepared",
    }
    status_map = {
        "won": "won",
        "lost": "lost",
        "skipped": "paused",
    }
    connection.execute(
        """
        UPDATE contacts
        SET stage = ?, status = COALESCE(?, status), last_contact_at = ?, updated_at = ?
        WHERE id = ?
        """,
        (
            stage_map.get(outcome, "contacted"),
            status_map.get(outcome),
            completed_at_iso,
            completed_at_iso,
            contact_id,
        ),
    )
