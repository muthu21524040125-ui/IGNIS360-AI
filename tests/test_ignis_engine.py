"""Focused behavior checks for the qualitative IGNIS fire prototype."""

from __future__ import annotations

import unittest

from backend.ignis.fire_engine import FireSimulation, FireState
from backend.ignis.metrics import calculate_metrics


class FireSimulationTests(unittest.TestCase):
    def make_simulation(self, **overrides: object) -> FireSimulation:
        options: dict[str, object] = {
            "rows": 7,
            "cols": 7,
            "ignition_points": [(3, 3)],
            "random_seed": 1234,
        }
        options.update(overrides)
        return FireSimulation(**options)

    def test_seed_and_checkpoint_make_steps_reproducible(self) -> None:
        first = self.make_simulation()
        second = self.make_simulation()

        for _ in range(5):
            first.step()
            second.step()

        self.assertEqual(first.get_state_grid(), second.get_state_grid())
        restored = FireSimulation.from_state(first.to_state())
        self.assertEqual(first.step(), restored.step())
        self.assertEqual(first.get_state_grid(), restored.get_state_grid())

    def test_burned_cells_cannot_be_reignited(self) -> None:
        simulation = self.make_simulation(
            rows=1,
            cols=1,
            ignition_points=[(0, 0)],
            burn_duration_steps=1,
        )

        simulation.step()
        self.assertEqual(simulation.grid[0][0], FireState.BURNED)
        simulation.step()

        self.assertEqual(simulation.grid[0][0], FireState.BURNED)
        self.assertEqual(simulation.active_fire_cells, 0)

    def test_suppression_protects_cells_and_consumes_configured_resources(self) -> None:
        simulation = self.make_simulation(
            rows=1,
            cols=1,
            ignition_points=[(0, 0)],
            resource_budget=2,
            resource_units_per_cell=0.5,
        )

        result = simulation.suppress([(0, 0)], effectiveness=1)

        self.assertEqual(simulation.grid[0][0], FireState.SUPPRESSED)
        self.assertEqual(result["resources_consumed"], 0.5)
        self.assertEqual(result["resources_available"], 1.5)
        self.assertEqual(simulation.step()[0][0], FireState.SUPPRESSED)

    def test_spread_probability_responds_to_environmental_factors(self) -> None:
        source = (2, 2)
        east = (2, 3)
        west = (2, 1)

        east_wind = self.make_simulation(
            wind_speed_mps=20,
            wind_direction_degrees=90,
        )
        self.assertGreater(
            east_wind.spread_probability(source, east),
            east_wind.spread_probability(source, west),
        )

        dry = self.make_simulation(
            relative_humidity_percent=10,
            fuel_moisture_percent=5,
            temperature_celsius=40,
            vegetation_density=1,
        )
        damp = self.make_simulation(
            relative_humidity_percent=90,
            fuel_moisture_percent=80,
            temperature_celsius=5,
            vegetation_density=0,
        )
        self.assertGreater(
            dry.spread_probability(source, east),
            damp.spread_probability(source, east),
        )

        grass = self.make_simulation(vegetation_type="grassland")
        wetland = self.make_simulation(vegetation_type="wetland")
        bare = self.make_simulation(vegetation_type="bare")
        self.assertGreater(
            grass.spread_probability(source, east),
            wetland.spread_probability(source, east),
        )
        self.assertEqual(bare.spread_probability(source, east), 0)

        flat = self.make_simulation()
        elevations = [[0.0 for _ in range(7)] for _ in range(7)]
        elevations[source[0]][source[1]] = 0
        elevations[east[0]][east[1]] = 30
        uphill = self.make_simulation(elevation_grid=elevations)
        self.assertGreater(
            uphill.spread_probability(source, east),
            flat.spread_probability(source, east),
        )

    def test_metrics_are_derived_from_current_grid_and_configuration(self) -> None:
        simulation = self.make_simulation(
            rows=2,
            cols=2,
            ignition_points=[(0, 0)],
            step_duration_seconds=30,
        )
        simulation.grid[0][0] = FireState.BURNED
        simulation.grid[0][1] = FireState.BURNING
        simulation.grid[1][0] = FireState.SUPPRESSED
        simulation.grid[1][1] = FireState.UNBURNED
        simulation.newly_ignited_cells = 2
        simulation.step_count = 4
        simulation.containment_step = 4
        simulation.resource_units_used = 3

        metrics = calculate_metrics(simulation)

        self.assertEqual(metrics["total_cells"], 4)
        self.assertEqual(metrics["total_burned_cells"], 1)
        self.assertEqual(metrics["burned_area_percent"], 50)
        self.assertEqual(metrics["active_fire_cells"], 1)
        self.assertEqual(metrics["suppressed_cells"], 1)
        self.assertEqual(metrics["fire_spread_rate_cells_per_step"], 2)
        self.assertEqual(metrics["time_to_containment_seconds"], 120)
        self.assertEqual(metrics["resource_consumption"], 3)
        self.assertEqual(metrics["protected_area_percent"], 50)


if __name__ == "__main__":
    unittest.main()
