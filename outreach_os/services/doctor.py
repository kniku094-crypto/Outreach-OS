"""Local diagnostics for Outreach OS."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import sqlite3

from outreach_os.config import AppConfig


@dataclass(slots=True)
class DoctorCheck:
    """A single doctor check result."""

    name: str
    ok: bool
    detail: str


def run_doctor(project_root: Path, config: AppConfig) -> list[DoctorCheck]:
    """Inspect the local setup and return a set of checks."""

    checks: list[DoctorCheck] = []
    database_path = project_root / config.paths.database
    required_dirs = [
        project_root / config.paths.imports_dir,
        project_root / config.paths.exports_dir,
        project_root / config.paths.backup_dir,
        project_root / config.paths.logs_dir,
        project_root / config.paths.reports_dir,
        project_root / "templates" / "prompts" / "research",
        project_root / "templates" / "prompts" / "linkedin",
        project_root / "templates" / "linkedin",
        project_root / "templates" / "followups",
    ]

    for directory in required_dirs:
        checks.append(
            DoctorCheck(
                name=f"directory:{directory.relative_to(project_root)}",
                ok=directory.exists(),
                detail="Present" if directory.exists() else "Missing",
            )
        )

    if database_path.exists():
        try:
            connection = sqlite3.connect(database_path)
            connection.execute("SELECT 1;").fetchone()
            connection.close()
            checks.append(DoctorCheck("database", True, f"Readable at {database_path}"))
        except sqlite3.Error:
            checks.append(DoctorCheck("database", False, f"Unreadable or corrupt: {database_path}"))
    else:
        checks.append(DoctorCheck("database", False, f"Missing database: {database_path}"))

    config_ok = (project_root / "data" / "config.json").exists()
    checks.append(
        DoctorCheck(
            "config",
            config_ok,
            "Found data/config.json" if config_ok else "Run init to create config.json",
        )
    )
    return checks
