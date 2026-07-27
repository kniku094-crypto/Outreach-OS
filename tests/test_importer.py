"""Tests for CSV import and queue generation."""

from pathlib import Path
import tempfile
import unittest

from outreach_os.config import load_config
from outreach_os.services.bootstrap import initialize_project
from outreach_os.services.importer import import_csv
from outreach_os.services.queue import get_today_queue


class ImporterTests(unittest.TestCase):
    def test_import_creates_contacts_and_tasks(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            _, _ = initialize_project(root)
            config = load_config(root)
            csv_path = root / "sample.csv"
            csv_path.write_text(
                "Brand,Founder,Website,LinkedIn,Email,Country\n"
                "Acme,Sam,acme.com,linkedin.com/in/sam,sam@acme.com,India\n",
                encoding="utf-8",
            )

            result = import_csv(csv_path, root / config.paths.database, config)
            queue = get_today_queue(root / config.paths.database)

            self.assertEqual(result.imported_contacts, 1)
            self.assertEqual(result.created_tasks, 1)
            self.assertEqual(len(queue), 1)

    def test_duplicate_rows_are_skipped(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            _, _ = initialize_project(root)
            config = load_config(root)
            csv_path = root / "sample.csv"
            csv_path.write_text(
                "Brand,Founder,Website,LinkedIn,Email,Country\n"
                "Acme,Sam,acme.com,linkedin.com/in/sam,sam@acme.com,India\n"
                "Acme,Sam,acme.com,linkedin.com/in/sam,sam@acme.com,India\n",
                encoding="utf-8",
            )

            result = import_csv(csv_path, root / config.paths.database, config)
            self.assertEqual(result.imported_contacts, 1)
            self.assertEqual(result.skipped_duplicates, 1)


if __name__ == "__main__":
    unittest.main()
