"""Tests for lead intelligence scoring and prioritization."""

from pathlib import Path
import tempfile
import unittest

from outreach_os.config import load_config
from outreach_os.db.connection import session
from outreach_os.services.bootstrap import initialize_project
from outreach_os.services.importer import import_csv
from outreach_os.services.intelligence.scorer import list_prioritized_leads, score_researched_leads
from outreach_os.services.research.website import research_website


SAMPLE_HTML = """
<html>
  <head>
    <title>Leaf & Ember | Premium Tea Gifts</title>
    <meta name="description" content="Premium tea brand from India with curated gift boxes and subscriptions." />
    <script src="https://cdn.shopify.com/s/files/app.js"></script>
  </head>
  <body>
    <h1>Premium Tea Gifts</h1>
    <h2>Tea Gift Box</h2>
    <p>Subscribe and save on loose leaf chai and wellness blends.</p>
    <p>Free shipping across India. Secure checkout. Read our reviews.</p>
    <a href="https://instagram.com/leafandember">Instagram</a>
    <a href="https://linkedin.com/company/leafandember">LinkedIn</a>
    <a href="/contact">Contact</a>
    <p>Questions? Email hello@leafandember.com</p>
    <p>Prices start at Rs. 499</p>
  </body>
</html>
"""


class IntelligenceTests(unittest.TestCase):
    def test_scoring_updates_contact_and_priority(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            initialize_project(root)
            config = load_config(root)
            csv_path = root / "sample.csv"
            csv_path.write_text(
                "Brand,Founder,Website,LinkedIn,Email,Country\n"
                "Leaf & Ember,Ananya,leafandember.com,linkedin.com/in/ananya,ananya@leafandember.com,India\n",
                encoding="utf-8",
            )
            import_csv(csv_path, root / config.paths.database, config)
            research_website(
                website="https://leafandember.com",
                config=config,
                project_root=root,
                database_path=root / config.paths.database,
                save=True,
                html_override=SAMPLE_HTML,
            )

            results = score_researched_leads(root / config.paths.database, config)

            self.assertEqual(len(results), 1)
            self.assertGreaterEqual(results[0].score, 80)
            with session(root / config.paths.database) as connection:
                contact = connection.execute(
                    "SELECT lead_score FROM contacts WHERE id = ?",
                    (results[0].contact_id,),
                ).fetchone()
                task = connection.execute(
                    "SELECT priority_bucket FROM tasks WHERE contact_id = ? AND status = 'pending'",
                    (results[0].contact_id,),
                ).fetchone()
            self.assertEqual(int(contact["lead_score"]), results[0].score)
            self.assertEqual(str(task["priority_bucket"]), results[0].priority_bucket)

    def test_prioritized_list_returns_ranked_leads(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            initialize_project(root)
            config = load_config(root)
            csv_path = root / "sample.csv"
            csv_path.write_text(
                "Brand,Founder,Website,LinkedIn,Email,Country\n"
                "Leaf & Ember,Ananya,leafandember.com,linkedin.com/in/ananya,ananya@leafandember.com,India\n",
                encoding="utf-8",
            )
            import_csv(csv_path, root / config.paths.database, config)
            research_website(
                website="https://leafandember.com",
                config=config,
                project_root=root,
                database_path=root / config.paths.database,
                save=True,
                html_override=SAMPLE_HTML,
            )
            score_researched_leads(root / config.paths.database, config)
            ranked = list_prioritized_leads(root / config.paths.database, limit=5)
            self.assertEqual(len(ranked), 1)
            self.assertEqual(ranked[0].brand_name, "Leaf & Ember")


if __name__ == "__main__":
    unittest.main()
