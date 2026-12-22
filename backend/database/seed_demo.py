"""Seed the local database with clearly labelled WILDTRACE demo records."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.database import SessionLocal, SystemEvent, init_db
from backend.wildtrace.models import AcousticEvent, WildlifeObservation
from backend.wildtrace.species_detector import species_group
from backend.wildtrace.synthetic_data import (
    generate_acoustic_events,
    generate_observations,
)

logger = logging.getLogger("ignis360.database.seed_demo")
_DEMO_SOURCE = "synthetic_demo"


def _seed_demo_data(session: Session) -> dict[str, int]:
    """Insert a small demo set only when that record type has no demo rows."""
    counts = {"observations": 0, "acoustic_events": 0}
    has_observations = session.scalar(
        select(WildlifeObservation.id)
        .where(
            WildlifeObservation.is_synthetic.is_(True),
            WildlifeObservation.source == _DEMO_SOURCE,
        )
        .limit(1)
    )
    if has_observations is None:
        observations = generate_observations(count=40, seed=41)
        session.add_all(
            [
                WildlifeObservation(
                    **item,
                    species_group=species_group(item["species"]),
                )
                for item in observations
            ]
        )
        counts["observations"] = len(observations)

    has_acoustic_events = session.scalar(
        select(AcousticEvent.id)
        .where(
            AcousticEvent.is_synthetic.is_(True),
            AcousticEvent.source == _DEMO_SOURCE,
        )
        .limit(1)
    )
    if has_acoustic_events is None:
        acoustic_events = generate_acoustic_events(count=12, seed=42)
        session.add_all([AcousticEvent(**item) for item in acoustic_events])
        counts["acoustic_events"] = len(acoustic_events)

    if any(counts.values()):
        session.add(
            SystemEvent(
                source="database",
                event_type="demo_seed",
                message=json.dumps(counts, sort_keys=True),
                created_at=datetime.now(timezone.utc),
            )
        )
    session.commit()
    return counts


def seed_demo_data() -> dict[str, int]:
    """Initialize the complete schema and add missing synthetic demo records."""
    init_db()
    with SessionLocal() as session:
        return _seed_demo_data(session)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")
    counts = seed_demo_data()
    logger.info("Demo data added: %s", counts)
    if not any(counts.values()):
        logger.info("Synthetic demo records already exist; database was unchanged.")


if __name__ == "__main__":
    main()
