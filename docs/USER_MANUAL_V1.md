# Outreach OS - User Manual (V1)

Welcome to Outreach OS, your local-first AI-powered operating system for B2B outreach.

## Core Philosophy

`AI Thinks -> Human Decides -> Human Sends -> AI Remembers`

The system prepares research, drafts, and insights. You make the final decision and take the final action.

## V1 Workflow

The primary workflow in V1 is a smooth pipeline from importing a lead to sending your first message.

1.  **`init`**: Initialize your project workspace. This creates the necessary folder structure, configuration file, and database.
    ```bash
    python -m outreach_os init
    ```

2.  **`doctor`**: Before starting, run the doctor command to check if all systems (Database, AI providers, Templates) are working correctly.
    ```bash
    python -m outreach_os doctor
    ```

3.  **`import`**: Import a list of leads from a CSV file. The system will create accounts, contacts, and initial tasks.
    ```bash
    python -m outreach_os import path/to/your/leads.csv
    ```

4.  **`research` & `score`**: Run the research and scoring engines to gather data and prioritize your leads.
    ```bash
    # Research all new contacts
    python -m outreach_os research --all
    # Score all researched contacts
    python -m outreach_os score --all
    ```

5.  **`strategy`**: Generate a strategic plan for a specific contact. This is the output of the Decision Engine.
    ```bash
    python -m outreach_os strategy --contact-id <contact_id>
    ```

6.  **`draft`**: Based on the generated strategy, create outreach drafts (e.g., LinkedIn message, email).
    ```bash
    python -m outreach_os draft --contact-id <contact_id>
    ```

7.  **`review`**: Open the interactive review screen to see the strategy and the draft, and then Approve, Edit, or Regenerate it.
    ```bash
    python -m outreach_os review --contact-id <contact_id>
    ```

8.  **`explain`**: Understand *why* a certain score or strategy was generated. This is crucial for building trust and debugging.
    ```bash
    python -m outreach_os explain --contact-id <contact_id>
    ```

9.  **`copy` & `done`**: After approving a draft, copy it to your clipboard, send it manually, and then mark the task as complete in the system.
    ```bash
    # The 'copy' command will be part of the 'review' screen
    ```bash
    python -m outreach_os done <task_id> --outcome sent
    ```