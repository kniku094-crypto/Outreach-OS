"""Import leads without using the full CLI parser."""

from pathlib import Path
import sys

from outreach_os.config import discover_project_root, load_config
from outreach_os.services.importer import import_csv


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python scripts/import_leads.py <csv_path>")

    root = discover_project_root()
    config = load_config(root)
    result = import_csv(Path(sys.argv[1]), root / config.paths.database, config)
    print(result)
