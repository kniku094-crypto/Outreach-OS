"""Tests for research extraction and summarization."""

from pathlib import Path
import tempfile
import unittest

from outreach_os.config import load_config
from outreach_os.services.bootstrap import initialize_project
from outreach_os.services.research.shopify_detector import detect_platform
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


class ResearchTests(unittest.TestCase):
    def test_detect_platform_shopify(self) -> None:
        self.assertEqual(detect_platform(SAMPLE_HTML), "Shopify")

    def test_research_website_with_manual_provider(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            initialize_project(root)
            config = load_config(root)
            research, _ = research_website(
                website="https://leafandember.com",
                config=config,
                project_root=root,
                database_path=root / config.paths.database,
                save=False,
                html_override=SAMPLE_HTML,
            )
            self.assertEqual(research.detected_platform, "Shopify")
            self.assertIn("Tea", research.category)
            self.assertIn("subscription", research.subscription_summary.lower())
            self.assertTrue(research.ai_summary)


if __name__ == "__main__":
    unittest.main()
