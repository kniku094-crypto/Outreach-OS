"""Filesystem helpers."""

from __future__ import annotations

from datetime import datetime
import shutil
from pathlib import Path


def ensure_directories(paths: list[Path]) -> None:
    """Create directories if they do not already exist."""

    for path in paths:
        path.mkdir(parents=True, exist_ok=True)


def backup_file(source: Path, backup_dir: Path) -> Path:
    """Create a timestamped backup and return the backup path."""

    backup_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    target = backup_dir / f"{source.stem}_{timestamp}{source.suffix}"
    shutil.copy2(source, target)
    return target
