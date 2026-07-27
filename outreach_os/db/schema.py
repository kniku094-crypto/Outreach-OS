"""Database schema and setup."""

from __future__ import annotations

from pathlib import Path

from outreach_os.db.connection import session


SCHEMA_STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS accounts (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        website TEXT UNIQUE,
        country TEXT,
        status TEXT NOT NULL DEFAULT 'new',
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS contacts (
        id TEXT PRIMARY KEY,
        account_id TEXT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
        full_name TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT 'Founder',
        linkedin_url TEXT UNIQUE,
        instagram_url TEXT,
        email TEXT UNIQUE,
        status TEXT NOT NULL DEFAULT 'new',
        state TEXT NOT NULL DEFAULT 'imported',
        priority INTEGER NOT NULL DEFAULT 50,
        lead_score INTEGER NOT NULL DEFAULT 0,
        notes_summary TEXT,
        last_contact_at TEXT,
        next_followup_at TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        UNIQUE(account_id, full_name)
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS research_profiles (
        id TEXT PRIMARY KEY,
        account_id TEXT NOT NULL UNIQUE REFERENCES accounts(id) ON DELETE CASCADE,
        brand_summary TEXT,
        industry TEXT,
        ecommerce_platform TEXT,
        country TEXT,
        products_summary TEXT,
        category TEXT,
        pricing_summary TEXT,
        apps_summary TEXT,
        reviews_summary TEXT,
        shipping_summary TEXT,
        subscription_summary TEXT,
        social_links_json TEXT,
        ai_summary TEXT,
        raw_source_url TEXT,
        last_researched_at TEXT,
        target_audience TEXT,
        usp TEXT,
        newsletter_summary TEXT,
        faq_summary TEXT,
        contact_info_summary TEXT,
        trust_signals_summary TEXT,
        opportunity_summary TEXT,
        confidence_score INTEGER,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS campaigns (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL UNIQUE,
        channel TEXT NOT NULL DEFAULT 'multi',
        status TEXT NOT NULL DEFAULT 'active',
        description TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS tasks (
        id TEXT PRIMARY KEY,
        contact_id TEXT NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
        campaign_id TEXT REFERENCES campaigns(id) ON DELETE SET NULL,
        type TEXT NOT NULL,
        title TEXT NOT NULL,
        description TEXT,
        status TEXT NOT NULL DEFAULT 'pending',
        due_at TEXT,
        priority_bucket TEXT NOT NULL DEFAULT 'LATER',
        platform TEXT NOT NULL DEFAULT 'manual',
        created_at TEXT NOT NULL,
        completed_at TEXT
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS drafts (
        id TEXT PRIMARY KEY,
        contact_id TEXT NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
        campaign_id TEXT REFERENCES campaigns(id) ON DELETE SET NULL,
        strategy_id TEXT,
        channel TEXT NOT NULL,
        template_name TEXT NOT NULL,
        version TEXT NOT NULL,
        version_number INTEGER,
        provider TEXT,
        prompt_version TEXT,
        subject TEXT,
        body TEXT NOT NULL,
        message TEXT,
        original_message TEXT,
        edited_message TEXT,
        diff_summary TEXT,
        tone TEXT,
        cta TEXT,
        qa_score REAL,
        personalization_score REAL,
        confidence_score INTEGER,
        explanation_json TEXT,
        quality_report_json TEXT, /* Generated, Reviewed, Edited, Approved, Copied, Sent */
        status TEXT NOT NULL DEFAULT 'drafted',
        approved_at TEXT,
        approved_by TEXT,
        used_at TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS contact_memories (
        id TEXT PRIMARY KEY,
        contact_id TEXT NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
        memory_type TEXT NOT NULL, /* conversation, business, personal, objection, note */
        memory_text TEXT NOT NULL,
        source TEXT NOT NULL DEFAULT 'human',
        confidence_score INTEGER NOT NULL DEFAULT 100,
        valid_until TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS follow_ups (
        id TEXT PRIMARY KEY,
        contact_id TEXT NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
        task_id TEXT REFERENCES tasks(id) ON DELETE SET NULL,
        scheduled_for TEXT NOT NULL,
        reason TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'pending',
        timezone TEXT NOT NULL,
        business_day_only INTEGER NOT NULL DEFAULT 1,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS artifacts (
        id TEXT PRIMARY KEY,
        contact_id TEXT NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
        kind TEXT NOT NULL,
        path TEXT NOT NULL,
        metadata_json TEXT,
        created_at TEXT NOT NULL
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS activities (
        id TEXT PRIMARY KEY,
        contact_id TEXT NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
        task_id TEXT REFERENCES tasks(id) ON DELETE SET NULL,
        type TEXT NOT NULL,
        channel TEXT NOT NULL DEFAULT 'manual',
        details TEXT,
        created_at TEXT NOT NULL
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS analytics_events (
        id TEXT PRIMARY KEY,
        account_id TEXT REFERENCES accounts(id) ON DELETE SET NULL,
        contact_id TEXT REFERENCES contacts(id) ON DELETE SET NULL,
        event_name TEXT NOT NULL,
        numeric_value REAL,
        metadata_json TEXT,
        created_at TEXT NOT NULL
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL,
        updated_at TEXT NOT NULL
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS lead_intelligence (
        id TEXT PRIMARY KEY,
        account_id TEXT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
        contact_id TEXT NOT NULL UNIQUE REFERENCES contacts(id) ON DELETE CASCADE,
        score INTEGER NOT NULL,
        priority_bucket TEXT NOT NULL,
        lead_temperature TEXT NOT NULL,
        recommended_angle TEXT NOT NULL,
        recommended_cta TEXT NOT NULL,
        confidence_score INTEGER NOT NULL,
        reasoning_json TEXT NOT NULL,
        signals_json TEXT NOT NULL,
        pain_points_json TEXT NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS strategy_cache (
        id TEXT PRIMARY KEY,
        contact_id TEXT NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
        account_id TEXT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
        input_signature TEXT NOT NULL,
        provider TEXT NOT NULL,
        prompt_version TEXT NOT NULL,
        primary_pain TEXT NOT NULL,
        secondary_pain TEXT NOT NULL,
        recommended_angle TEXT NOT NULL,
        tone TEXT NOT NULL,
        cta TEXT NOT NULL, /* Confidence Breakdown */
        confidence_overall INTEGER NOT NULL,
        confidence_research INTEGER,
        confidence_opportunity INTEGER,
        confidence_strategy INTEGER,
        reasoning_json TEXT NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_contacts_account_id ON contacts(account_id);",
    "CREATE INDEX IF NOT EXISTS idx_contact_memories_contact_created ON contact_memories(contact_id, created_at DESC);",
    "CREATE INDEX IF NOT EXISTS idx_tasks_contact_status_due ON tasks(contact_id, status, due_at);",
    "CREATE INDEX IF NOT EXISTS idx_followups_contact_status_due ON follow_ups(contact_id, status, scheduled_for);",
    "CREATE INDEX IF NOT EXISTS idx_activities_contact_created ON activities(contact_id, created_at);",
    "CREATE INDEX IF NOT EXISTS idx_accounts_name ON accounts(name);",
    "CREATE INDEX IF NOT EXISTS idx_lead_intelligence_priority_score ON lead_intelligence(priority_bucket, score DESC);",
    "CREATE INDEX IF NOT EXISTS idx_strategy_cache_contact_updated ON strategy_cache(contact_id, updated_at DESC);",
    "CREATE INDEX IF NOT EXISTS idx_drafts_contact_type_version ON drafts(contact_id, channel, version);",
]

RESEARCH_PROFILE_MIGRATIONS = {
    "brand_summary": "ALTER TABLE research_profiles ADD COLUMN brand_summary TEXT;",
    "industry": "ALTER TABLE research_profiles ADD COLUMN industry TEXT;",
    "target_audience": "ALTER TABLE research_profiles ADD COLUMN target_audience TEXT;",
    "usp": "ALTER TABLE research_profiles ADD COLUMN usp TEXT;",
    "newsletter_summary": "ALTER TABLE research_profiles ADD COLUMN newsletter_summary TEXT;",
    "faq_summary": "ALTER TABLE research_profiles ADD COLUMN faq_summary TEXT;",
    "contact_info_summary": "ALTER TABLE research_profiles ADD COLUMN contact_info_summary TEXT;",
    "trust_signals_summary": "ALTER TABLE research_profiles ADD COLUMN trust_signals_summary TEXT;",
    "opportunity_summary": "ALTER TABLE research_profiles ADD COLUMN opportunity_summary TEXT;",
    "confidence_score": "ALTER TABLE research_profiles ADD COLUMN confidence_score INTEGER;",
}


def initialize_database(database_path: Path) -> None:
    """Create the full database schema."""

    database_path.parent.mkdir(parents=True, exist_ok=True)
    with session(database_path) as connection:
        for statement in SCHEMA_STATEMENTS:
            connection.execute(statement)
        existing_columns = {
            str(row["name"])
            for row in connection.execute("PRAGMA table_info(research_profiles);").fetchall()
        }
        for column_name, statement in RESEARCH_PROFILE_MIGRATIONS.items():
            if column_name not in existing_columns:
                connection.execute(statement)
