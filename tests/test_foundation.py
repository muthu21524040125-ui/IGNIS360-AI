"""Foundation checks that do not require a running server or trained models."""

from __future__ import annotations

import unittest
from pathlib import Path


class FoundationTests(unittest.TestCase):
    """Verify project paths and configuration load correctly."""

    def test_project_root_contains_backend(self) -> None:
        """The repository root should contain the backend package."""
        root = Path(__file__).resolve().parent.parent
        self.assertTrue((root / "backend" / "main.py").is_file())
        self.assertTrue((root / "backend" / "config.py").is_file())

    def test_settings_load(self) -> None:
        """Settings should expose identity fields and a SQLite path."""
        from backend.config import settings

        self.assertEqual(settings.project_name, "IGNIS 360 AI")
        self.assertEqual(settings.powered_by, "WILDTRACE AI")
        self.assertTrue(str(settings.database_path).endswith("ignis360.db"))


if __name__ == "__main__":
    unittest.main()
