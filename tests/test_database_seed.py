"""Checks for the opt-in synthetic database seeder."""

from __future__ import annotations

import unittest

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from backend.database import Base, SystemEvent
from backend.database.seed_demo import _seed_demo_data
from backend.wildtrace.models import AcousticEvent, WildlifeObservation


class DemoDatabaseSeedTests(unittest.TestCase):
    def test_seed_is_synthetic_and_idempotent(self) -> None:
        engine = create_engine("sqlite://")
        Base.metadata.create_all(engine)
        try:
            with Session(engine) as session:
                first = _seed_demo_data(session)
                second = _seed_demo_data(session)

                observation_count = session.scalar(
                    select(func.count()).select_from(WildlifeObservation)
                )
                acoustic_count = session.scalar(
                    select(func.count()).select_from(AcousticEvent)
                )
                real_observation_count = session.scalar(
                    select(func.count())
                    .select_from(WildlifeObservation)
                    .where(WildlifeObservation.is_synthetic.is_(False))
                )
                events = session.scalars(select(SystemEvent)).all()

            self.assertEqual(first, {"observations": 40, "acoustic_events": 12})
            self.assertEqual(second, {"observations": 0, "acoustic_events": 0})
            self.assertEqual(observation_count, 40)
            self.assertEqual(acoustic_count, 12)
            self.assertEqual(real_observation_count, 0)
            self.assertEqual(len(events), 1)
            self.assertEqual(events[0].event_type, "demo_seed")
        finally:
            Base.metadata.drop_all(engine)
            engine.dispose()


if __name__ == "__main__":
    unittest.main()
