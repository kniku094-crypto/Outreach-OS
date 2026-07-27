"""Tests for prompt loading and rendering."""

from pathlib import Path
import tempfile
import unittest

from outreach_os.config import load_config
from outreach_os.services.bootstrap import initialize_project
from outreach_os.services.prompts import PromptManager


class PromptManagerTests(unittest.TestCase):
    def test_loads_versioned_prompt(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            initialize_project(root)
            config = load_config(root)
            manager = PromptManager(root, config)
            prompt = manager.load("research")
            self.assertEqual(prompt.version, "v1")
            self.assertIn("Analyze the public website", prompt.content)

    def test_renders_prompt_context(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            initialize_project(root)
            config = load_config(root)
            manager = PromptManager(root, config)
            rendered = manager.render("research", {"brand_name": "Acme", "website": "acme.com"})
            self.assertIn("Acme", rendered)
            self.assertIn("acme.com", rendered)


if __name__ == "__main__":
    unittest.main()
