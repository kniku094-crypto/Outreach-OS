"""Small terminal UX helpers using ANSI-safe output."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime


class Color:
    """ANSI color palette."""

    RESET = "\033[0m"
    BOLD = "\033[1m"
    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    BLUE = "\033[34m"
    CYAN = "\033[36m"
    MAGENTA = "\033[35m"
    DIM = "\033[2m"


def style(text: str, *codes: str) -> str:
    """Wrap text in ANSI codes."""

    return "".join(codes) + text + Color.RESET


def print_header(title: str, subtitle: str | None = None) -> None:
    """Print a section header."""

    print(style(title, Color.BOLD, Color.CYAN))
    if subtitle:
        print(style(subtitle, Color.DIM))


def print_status(label: str, message: str, level: str = "info") -> None:
    """Print a status line."""

    color = {
        "info": Color.BLUE,
        "success": Color.GREEN,
        "warning": Color.YELLOW,
        "error": Color.RED,
    }.get(level, Color.BLUE)
    print(f"{style(label.upper(), Color.BOLD, color)} {message}")


def render_table(headers: list[str], rows: Iterable[list[str]]) -> None:
    """Render a simple ASCII table."""

    rows_list = [headers, *rows]
    widths = [max(len(row[index]) for row in rows_list) for index in range(len(headers))]
    divider = "+".join("-" * (width + 2) for width in widths)
    print(divider)
    print(
        "|".join(f" {headers[index].ljust(widths[index])} " for index in range(len(headers)))
    )
    print(divider)
    for row in rows:
        print("|".join(f" {row[index].ljust(widths[index])} " for index in range(len(headers))))
    print(divider)


def fmt_datetime(value: datetime | None) -> str:
    """Format a datetime for CLI output."""

    if value is None:
        return "-"
    return value.strftime("%Y-%m-%d %H:%M")
