"""Tests for task completion and follow-up scheduling."""

from pathlib import Path
import tempfile
import unittest

from outreach_os.config import load_config
from outreach_os.db.connection import session
from outreach_os.services.bootstrap import initialize_project
from outreach_os.services.importer import import_csv
from outreach_os.services.queue import get_today_queue
from outreach_os.services.tasks import mark_task_done


class TaskTests(unittest.TestCase):
    def test_sent_outcome_creates_followup(self) -> None:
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
            import_csv(csv_path, root / config.paths.database, config)
            queue = get_today_queue(root / config.paths.database)

            mark_task_done(root / config.paths.database, queue[0].task_id, "sent", config)

            with session(root / config.paths.database) as connection:
                followups = connection.execute("SELECT COUNT(*) AS count FROM follow_ups").fetchone()
                pending_tasks = connection.execute(
                    "SELECT COUNT(*) AS count FROM tasks WHERE status = 'pending'"
                ).fetchone()
            self.assertEqual(int(followups["count"]), 1)
            self.assertEqual(int(pending_tasks["count"]), 1)


if __name__ == "__main__":
    unittest.main()
