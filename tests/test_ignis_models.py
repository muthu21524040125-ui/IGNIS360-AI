"""Persistence checks for the IGNIS SQLAlchemy schema."""

from __future__ import annotations

import unittest
from datetime import datetime, timezone

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from backend.database import Base
from backend.ignis.models import Scenario, Simulation, SimulationStep


class IgnisPersistenceTests(unittest.TestCase):
    def test_simulation_steps_and_scenarios_round_trip(self) -> None:
        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(bind=engine)

        with Session(engine) as session:
            simulation = Simulation(
                forest_id="forest-test",
                status="created",
                config={"random_seed": 12},
                engine_state={"fire_state_grid": [[1]]},
                scenario_type="baseline",
            )
            session.add(simulation)
            session.flush()

            step = SimulationStep(
                simulation_id=simulation.id,
                step=0,
                fire_state_grid=[[1]],
                metrics={"active_fire_cells": 1},
                event_type="initial",
                created_at=datetime.now(timezone.utc),
            )
            scenario = Scenario(
                comparison_id="comparison-test",
                source_simulation_id=simulation.id,
                simulation_id=simulation.id,
                name="Baseline",
                strategy="baseline",
                results={"burned_area_percent": 0},
                created_at=datetime.now(timezone.utc),
            )
            session.add_all([step, scenario])
            session.commit()

            stored_step = session.scalar(select(SimulationStep))
            stored_scenario = session.scalar(select(Scenario))

            self.assertEqual(stored_step.fire_state_grid, [[1]])
            self.assertEqual(stored_step.metrics["active_fire_cells"], 1)
            self.assertEqual(stored_scenario.results["burned_area_percent"], 0)

        engine.dispose()


if __name__ == "__main__":
    unittest.main()
