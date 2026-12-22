"""SQLite initialization checks for the IGNIS 360 AI foundation schema."""

from __future__ import annotations

import unittest

from backend.database import SchemaMeta, SessionLocal, SystemEvent, init_db


class DatabaseInitializationTests(unittest.TestCase):
    """Confirm tables exist and the foundation schema row is present."""

    def test_initialization_creates_schema(self) -> None:
        """init_db should create tables and seed schema_meta."""
        init_db()

        with SessionLocal() as session:
            meta = session.query(SchemaMeta).first()
            event = (
                session.query(SystemEvent)
                .filter(SystemEvent.event_type == "init")
                .first()
            )

        self.assertIsNotNone(meta)
        self.assertEqual(meta.version, "0.1.0-foundation")
        self.assertIsNotNone(event)


if __name__ == "__main__":
    unittest.main()
