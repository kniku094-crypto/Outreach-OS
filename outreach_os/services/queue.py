"""Daily queue and activity summaries."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from outreach_os.db.connection import session
from outreach_os.models.types import QueueItem


def parse_optional_datetime(value: str | None) -> datetime | None:
    """Convert an ISO string to datetime when present."""

    if not value:
        return None
    return datetime.fromisoformat(value)


def get_today_queue(database_path: Path, limit: int = 20) -> list[QueueItem]:
    """Return tasks that are due and pending."""

    now_iso = datetime.now().isoformat(timespec="seconds")
    with session(database_path) as connection:
        rows = connection.execute(
            """
            SELECT
                tasks.id AS task_id,
                contacts.id AS contact_id,
                accounts.name AS account_name,
                contacts.full_name AS contact_name,
                tasks.type AS task_type,
                tasks.status AS status,
                tasks.due_at AS due_at,
                contacts.lead_score AS lead_score,
                COALESCE(lead_intelligence.priority_bucket, tasks.priority_bucket) AS priority_bucket,
                tasks.platform AS platform
            FROM tasks
            JOIN contacts ON contacts.id = tasks.contact_id
            JOIN accounts ON accounts.id = contacts.account_id
            LEFT JOIN lead_intelligence ON lead_intelligence.contact_id = contacts.id
            WHERE tasks.status = 'pending'
              AND (tasks.due_at IS NULL OR tasks.due_at <= ?)
            ORDER BY
                CASE tasks.priority_bucket
                    WHEN 'TODAY' THEN 1
                    WHEN 'TOMORROW' THEN 2
                    WHEN 'LATER' THEN 3
                    ELSE 4
                END,
                contacts.lead_score DESC,
                tasks.created_at ASC
            LIMIT ?
            """,
            (now_iso, limit),
        ).fetchall()

    return [
        QueueItem(
            task_id=str(row["task_id"]),
            contact_id=str(row["contact_id"]),
            account_name=str(row["account_name"]),
            contact_name=str(row["contact_name"]),
            task_type=str(row["task_type"]),
            status=str(row["status"]),
            due_at=parse_optional_datetime(row["due_at"]),
            lead_score=int(row["lead_score"]),
            priority_bucket=str(row["priority_bucket"]),
            platform=str(row["platform"]),
        )
        for row in rows
    ]
