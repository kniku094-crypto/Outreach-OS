"""Lead import pipeline."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import re
import sqlite3
from urllib.parse import urlparse
from uuid import uuid4

from outreach_os.config import AppConfig
from outreach_os.db.connection import session
from outreach_os.exceptions import ValidationError
from outreach_os.models.types import ImportResult


CSV_FIELD_ALIASES = {
    "brand": "brand",
    "company": "brand",
    "account": "brand",
    "founder": "founder",
    "name": "founder",
    "website": "website",
    "site": "website",
    "linkedin": "linkedin",
    "linkedin_url": "linkedin",
    "instagram": "instagram",
    "instagram_url": "instagram",
    "email": "email",
    "country": "country",
    "campaign": "campaign",
}

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@dataclass(slots=True)
class NormalizedLead:
    """Cleaned lead data ready for insertion."""

    brand: str
    founder: str
    website: str
    linkedin: str
    instagram: str
    email: str
    country: str
    campaign: str


def normalize_url(value: str) -> str:
    """Normalize and validate URLs used during import."""

    value = value.strip()
    if not value:
        return ""
    parsed = urlparse(value if "://" in value else f"https://{value}")
    if not parsed.netloc:
        raise ValidationError(f"Invalid URL: {value}")
    return parsed.geturl()


def normalize_email(value: str) -> str:
    """Normalize and validate emails."""

    value = value.strip().lower()
    if not value:
        return ""
    if not EMAIL_RE.match(value):
        raise ValidationError(f"Invalid email: {value}")
    return value


def normalize_row(row: dict[str, str], default_campaign: str) -> NormalizedLead | None:
    """Map imported CSV headers into the normalized schema."""

    normalized = {
        standard_key: ""
        for standard_key in {"brand", "founder", "website", "linkedin", "instagram", "email", "country", "campaign"}
    }
    for key, value in row.items():
        standard_key = CSV_FIELD_ALIASES.get(key.strip().lower())
        if standard_key:
            normalized[standard_key] = value.strip()

    if not any(normalized.values()):
        return None

    brand = normalized["brand"]
    founder = normalized["founder"] or "Unknown Founder"
    if not brand:
        raise ValidationError("Brand/Company is required.")

    return NormalizedLead(
        brand=brand,
        founder=founder,
        website=normalize_url(normalized["website"]) if normalized["website"] else "",
        linkedin=normalize_url(normalized["linkedin"]) if normalized["linkedin"] else "",
        instagram=normalize_url(normalized["instagram"]) if normalized["instagram"] else "",
        email=normalize_email(normalized["email"]) if normalized["email"] else "",
        country=normalized["country"],
        campaign=normalized["campaign"] or default_campaign,
    )


def calculate_lead_score(lead: NormalizedLead) -> int:
    """Assign a first-pass lead score using data completeness."""

    score = 30
    if lead.website:
        score += 20
    if lead.linkedin:
        score += 15
    if lead.email:
        score += 15
    if lead.instagram:
        score += 5
    if lead.country:
        score += 5
    if "shop" in lead.website or "store" in lead.website:
        score += 10
    return min(score, 100)


def priority_bucket(score: int) -> str:
    """Convert a numeric score into an action bucket."""

    if score >= 90:
        return "TODAY"
    if score >= 80:
        return "TOMORROW"
    if score >= 60:
        return "LATER"
    return "LOW"


def get_or_create_campaign(
    connection: sqlite3.Connection,
    campaign_name: str,
    now_iso: str,
) -> str:
    """Fetch or create the campaign row."""

    row = connection.execute("SELECT id FROM campaigns WHERE name = ?", (campaign_name,)).fetchone()
    if row:
        return str(row["id"])

    campaign_id = str(uuid4())
    connection.execute(
        """
        INSERT INTO campaigns (id, name, channel, status, description, created_at, updated_at)
        VALUES (?, ?, 'multi', 'active', ?, ?, ?)
        """,
        (campaign_id, campaign_name, "Auto-created during import.", now_iso, now_iso),
    )
    return campaign_id


def find_existing_contact(connection: sqlite3.Connection, lead: NormalizedLead) -> sqlite3.Row | None:
    """Check whether a lead already exists using strong identifiers."""

    if lead.email:
        row = connection.execute("SELECT * FROM contacts WHERE email = ?", (lead.email,)).fetchone()
        if row:
            return row
    if lead.linkedin:
        row = connection.execute(
            "SELECT * FROM contacts WHERE linkedin_url = ?",
            (lead.linkedin,),
        ).fetchone()
        if row:
            return row
    if lead.website:
        row = connection.execute(
            """
            SELECT contacts.* FROM contacts
            JOIN accounts ON accounts.id = contacts.account_id
            WHERE accounts.website = ? AND lower(contacts.full_name) = lower(?)
            """,
            (lead.website, lead.founder),
        ).fetchone()
        if row:
            return row
    return connection.execute(
        """
        SELECT contacts.* FROM contacts
        JOIN accounts ON accounts.id = contacts.account_id
        WHERE lower(accounts.name) = lower(?) AND lower(contacts.full_name) = lower(?)
        """,
        (lead.brand, lead.founder),
    ).fetchone()


def upsert_account(connection: sqlite3.Connection, lead: NormalizedLead, now_iso: str) -> str:
    """Create or update the account row."""

    row = None
    if lead.website:
        row = connection.execute("SELECT id FROM accounts WHERE website = ?", (lead.website,)).fetchone()
    if row is None:
        row = connection.execute("SELECT id FROM accounts WHERE lower(name) = lower(?)", (lead.brand,)).fetchone()
    if row:
        account_id = str(row["id"])
        connection.execute(
            """
            UPDATE accounts
            SET website = COALESCE(NULLIF(?, ''), website),
                country = COALESCE(NULLIF(?, ''), country),
                updated_at = ?
            WHERE id = ?
            """,
            (lead.website, lead.country, now_iso, account_id),
        )
        return account_id

    account_id = str(uuid4())
    connection.execute(
        """
        INSERT INTO accounts (id, name, website, country, status, created_at, updated_at)
        VALUES (?, ?, ?, ?, 'new', ?, ?)
        """,
        (account_id, lead.brand, lead.website or None, lead.country or None, now_iso, now_iso),
    )
    return account_id


def create_contact(
    connection: sqlite3.Connection,
    account_id: str,
    lead: NormalizedLead,
    score: int,
    now_iso: str,
) -> str:
    """Create a new contact row."""

    contact_id = str(uuid4())
    connection.execute(
        """
        INSERT INTO contacts (
            id, account_id, full_name, role, linkedin_url, instagram_url, email,
            status, stage, priority, lead_score, created_at, updated_at
        )
        VALUES (?, ?, ?, 'Founder', ?, ?, ?, 'new', 'discovered', ?, ?, ?, ?)
        """,
        (
            contact_id,
            account_id,
            lead.founder,
            lead.linkedin or None,
            lead.instagram or None,
            lead.email or None,
            score,
            score,
            now_iso,
            now_iso,
        ),
    )
    return contact_id


def create_outreach_task(
    connection: sqlite3.Connection,
    contact_id: str,
    campaign_id: str,
    lead: NormalizedLead,
    score: int,
    now_iso: str,
) -> None:
    """Create the first manual review task for a contact."""

    task_id = str(uuid4())
    connection.execute(
        """
        INSERT INTO tasks (
            id, contact_id, campaign_id, type, title, description, status,
            due_at, priority_bucket, platform, created_at
        )
        VALUES (?, ?, ?, 'prepare_outreach', ?, ?, 'pending', ?, ?, 'manual', ?)
        """,
        (
            task_id,
            contact_id,
            campaign_id,
            f"Review outreach prep for {lead.brand}",
            "AI can prepare research and drafts; human must review and send manually.",
            now_iso,
            priority_bucket(score),
            now_iso,
        ),
    )
    connection.execute(
        """
        INSERT INTO activities (id, contact_id, task_id, type, channel, details, created_at)
        VALUES (?, ?, ?, 'imported', 'system', ?, ?)
        """,
        (str(uuid4()), contact_id, task_id, f"Imported lead for {lead.brand}.", now_iso),
    )


def import_csv(csv_path: Path, database_path: Path, config: AppConfig) -> ImportResult:
    """Import leads from a CSV file into the normalized CRM."""

    if not csv_path.exists():
        raise ValidationError(f"CSV file not found: {csv_path}")

    result = ImportResult()
    with csv_path.open("r", newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValidationError("CSV file has no header row.")

        with session(database_path) as connection:
            for raw_row in reader:
                try:
                    lead = normalize_row(raw_row, config.default_campaign)
                except ValidationError:
                    result.skipped_invalid += 1
                    continue

                if lead is None:
                    result.skipped_empty += 1
                    continue

                now_iso = datetime.now().isoformat(timespec="seconds")
                if find_existing_contact(connection, lead):
                    result.skipped_duplicates += 1
                    continue

                account_id = upsert_account(connection, lead, now_iso)
                campaign_id = get_or_create_campaign(connection, lead.campaign, now_iso)
                score = calculate_lead_score(lead)
                contact_id = create_contact(connection, account_id, lead, score, now_iso)
                create_outreach_task(connection, contact_id, campaign_id, lead, score, now_iso)

                result.imported_contacts += 1
                result.created_tasks += 1

            result.imported_accounts = int(
                connection.execute("SELECT COUNT(*) AS count FROM accounts").fetchone()["count"]
            )

    return result
