"""SQLite connection helpers."""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
import sqlite3
from typing import Iterator

from outreach_os.exceptions import DatabaseError


def connect(database_path: Path) -> sqlite3.Connection:
    """Open a SQLite connection with safety defaults."""

    try:
        connection = sqlite3.connect(database_path)
    except sqlite3.Error as exc:
        raise DatabaseError(f"Unable to open database: {database_path}") from exc
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON;")
    connection.execute("PRAGMA journal_mode = WAL;")
    return connection


@contextmanager
def session(database_path: Path) -> Iterator[sqlite3.Connection]:
    """Yield a managed database session."""

    connection = connect(database_path)
    try:
        yield connection
        connection.commit()
    except sqlite3.Error as exc:
        connection.rollback()
        raise DatabaseError("Database operation failed.") from exc
    finally:
        connection.close()
