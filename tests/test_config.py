"""Tests for configuration helpers."""

from pathlib import Path
import tempfile
import unittest

from outreach_os.config import AppConfig, load_config, save_config, update_config_value


class ConfigTests(unittest.TestCase):
    def test_save_and_load_config(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            config = AppConfig()
            save_config(config, root)
            loaded = load_config(root)
            self.assertEqual(loaded.default_campaign, "Primary Outreach")

    def test_update_nested_value(self) -> None:
        config = AppConfig()
        updated = update_config_value(config, "reminders.default_followup_days", "5")
        self.assertEqual(updated.reminders.default_followup_days, 5)


if __name__ == "__main__":
    unittest.main()
