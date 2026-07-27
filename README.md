# Outreach OS

Outreach OS is a local-first AI-powered operating system for consultants, agencies, and freelancers running B2B outreach.

Core philosophy:

`AI Thinks -> Human Decides -> Human Sends -> AI Remembers`

The system prepares research, drafts, follow-up reminders, and CRM updates. It does not send emails, LinkedIn messages, or Instagram DMs. Every communication remains a human decision and a human action.

## What exists in v0.4

This foundation is intentionally built as a usable core rather than a demo scaffold:

- Modular Python package with CLI entrypoint
- Normalized SQLite CRM schema
- Config-driven local project setup
- CSV lead import with validation and deduplication
- Website research engine with platform detection and opportunity estimates
- Prompt manager with versioned prompt files
- AI provider abstraction with manual, OpenAI, Gemini, Groq, Ollama, and Anthropic adapters
- Lead intelligence engine for understanding, scoring, and prioritization
- Daily queue for pending manual outreach work
- Task completion flow with human-confirmed outcomes
- Automatic follow-up scheduling after a confirmed send
- Structured JSON logging
- Test suite for config, import, research, intelligence, and follow-up logic

## Architecture

The code is organized to avoid architectural dead ends and to support future migration toward desktop UI, web UI, REST APIs, plugins, and SaaS deployment.

Product blueprint for the next milestones:

- [Outreach OS V1 Blueprint](./docs/OUTREACH_OS_V1_BLUEPRINT.md)

### Package layout

```text
outreach_os/
  cli.py
  config.py
  exceptions.py
  db/
    connection.py
    schema.py
  models/
    types.py
  services/
    ai/
      base.py
      providers.py
    bootstrap.py
    doctor.py
    importer.py
    intelligence/
      scorer.py
    prompts.py
    queue.py
    research/
      extractor.py
      shopify_detector.py
      summary.py
      website.py
    tasks.py
  utils/
    console.py
    files.py
    logging.py
```

### Database design

The current schema is normalized around:

- `accounts`
- `contacts`
- `research_profiles`
- `campaigns`
- `tasks`
- `drafts`
- `follow_ups`
- `artifacts`
- `activities`
- `analytics_events`
- `lead_intelligence`
- `settings`

This keeps CRM state, tasks, follow-ups, and reporting events separate so we can later add team support, campaign layers, AI providers, desktop UI, and APIs without a rewrite.

## Local folder structure

```text
data/
  outreach.sqlite
  config.json
  imports/
  exports/
  backups/
templates/
  prompts/
    research/
    linkedin/
    email/
    followup/
    loom/
    summary/
    intelligence/
  emails/
  linkedin/
  followups/
  reports/
logs/
reports/
assets/
scripts/
tests/
demo/
```

## Commands

Initialize the project:

```bash
python -m outreach_os init
```

Run diagnostics:

```bash
python -m outreach_os doctor
```

Show config:

```bash
python -m outreach_os config show
```

Update config:

```bash
python -m outreach_os config set reminders.default_followup_days 3
python -m outreach_os config set reminders.timezone Asia/Kolkata
```

Import leads:

```bash
python -m outreach_os import demo/new\ thing.csv
```

Research a website:

```bash
python -m outreach_os research https://example.com
python -m outreach_os research leafandember.com --no-save
```

Score researched leads:

```bash
python -m outreach_os score --all
python -m outreach_os score --account-id <account_id>
python -m outreach_os score --contact-id <contact_id>
```

Show prioritized leads:

```bash
python -m outreach_os prioritize --limit 15
```

Show today's queue:

```bash
python -m outreach_os today --limit 20
```

Mark a task after manual action:

```bash
python -m outreach_os done <task_id> --outcome sent --note "Reviewed and sent manually on LinkedIn"
```

Create a database backup:

```bash
python -m outreach_os backup
```

## CSV import

The importer currently understands these headers, with aliases supported case-insensitively:

- `Brand` or `Company`
- `Founder`
- `Website`
- `LinkedIn`
- `Instagram`
- `Email`
- `Country`
- `Campaign`

Import behavior:

- Skips empty rows
- Validates URLs and emails
- Deduplicates by email, LinkedIn, website + founder, and brand + founder
- Creates accounts, contacts, campaigns, tasks, and initial activity logs
- Scores leads using a first-pass completeness score

## Configuration

Everything important is config-driven instead of hardcoded:

- Database location
- Import/export/backup/log directories
- AI provider selection
- Prompt version selection
- Prompt root
- Intelligence thresholds and preferred industries
- Reminder timezone
- Working hours
- Holiday-aware business-day follow-ups
- Browser and clipboard settings

Secrets must come from environment variables, not source code.

## Testing

Run the local test suite:

```bash
python -m unittest discover -s tests -p "test_*.py"
```

## Engineering rules enforced in this version

- Local-first design
- No auto-send behavior
- Human-confirmed state transitions
- Normalized schema
- Typed Python code
- Config-driven paths
- Structured logs
- Safe error handling for expected user mistakes
- Backup command for database snapshots

## Current trade-offs

Two intentional choices differ slightly from the original roadmap because they create a better long-term foundation:

- `accounts` and `contacts` are separate instead of a single `leads` table.
  This supports multiple contacts per brand, later team workflows, and cleaner CRM history.
- The CLI is built on the Python standard library for now.
  This keeps the first version highly portable and dependency-light while still leaving room for a richer UI layer later.

## Future roadmap

Near-term milestones:

- Draft generation from versioned prompts
- PDF artifact personalization
- Analytics rollups and weekly reports
- QA checks for draft quality and spam risk
- Calendar-aware reminder engine
- Plugin-ready integrations layer

Long-term direction:

- Desktop app
- Web dashboard
- REST API
- Team collaboration
- Multiple businesses and campaigns
- SaaS deployment

## Troubleshooting

- If `config.json` is missing, run `python -m outreach_os init`.
- If the database appears corrupted, restore from `data/backups/` or re-run `init` in a fresh folder.
- If a CSV row is skipped, check for missing `Brand`, invalid URLs, or invalid email formatting.
- If no tasks appear in `today`, verify import succeeded and tasks are not already completed.

## Design principle

If a better architecture, database design, workflow, or engineering decision exists than the initial proposal, Outreach OS should prefer the better trade-off instead of following the first draft blindly.
